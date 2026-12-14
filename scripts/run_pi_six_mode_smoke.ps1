param(
    [Parameter(Mandatory = $true)]
    [string]$ApiKey1,

    [Parameter(Mandatory = $true)]
    [string]$ApiKey2,

    [string]$Model = "gpt-5.6-luna",
    [int]$MaxIteration = 5,
    [int]$PhaseTimeoutSeconds = 1800,
    [int]$RunTimeoutSeconds = 10800,
    [ValidateSet("rag_whole_mcp", "rag_atomic_mcp")]
    [string]$AblationMode = "rag_atomic_mcp",
    [string]$CodeqlLinuxContext = "",
    [switch]$SkipBuild
)

$ErrorActionPreference = "Stop"
if (Test-Path variable:PSNativeCommandUseErrorActionPreference) {
    $PSNativeCommandUseErrorActionPreference = $false
}

function Assert-ApiKey([string]$Value, [string]$Name) {
    if ([string]::IsNullOrWhiteSpace($Value)) {
        throw "$Name is empty"
    }
    if (@($Value.ToCharArray() | Where-Object { [char]::IsWhiteSpace($_) -or [char]::IsControl($_) }).Count -gt 0) {
        throw "$Name contains whitespace or control characters"
    }
}

Assert-ApiKey $ApiKey1 "ApiKey1"
Assert-ApiKey $ApiKey2 "ApiKey2"
if ($MaxIteration -lt 1) {
    throw "MaxIteration must be positive"
}
if ($PhaseTimeoutSeconds -lt 1 -or $RunTimeoutSeconds -lt $PhaseTimeoutSeconds) {
    throw "Timeouts must be positive and RunTimeoutSeconds must cover PhaseTimeoutSeconds"
}

$projectRoot = Split-Path -Parent $PSScriptRoot
$composeFile = Join-Path $projectRoot "docker-compose.pi.yml"
$runId = Get-Date -Format "yyyyMMdd_HHmmss"
$hostRunRoot = Join-Path $projectRoot "output/pi/six-mode-smoke/$runId"
$containerRunRoot = "/app/output/six-mode-smoke/$runId"
$task = "datasets/ha_pilot_5/prepared/eval-detected/task.json"
$compactionModes = @("native", "priority", "layered")

# Older checkouts used runtime/.runtime, while this checkout stores the ignored
# Linux archive directly under .runtime. Resolve either layout before Compose
# evaluates its additional build context.
$contextCandidates = @()
if (-not [string]::IsNullOrWhiteSpace($CodeqlLinuxContext)) {
    $contextCandidates += $CodeqlLinuxContext
}
elseif (-not [string]::IsNullOrWhiteSpace($env:CODEQL_LINUX_CONTEXT)) {
    $contextCandidates += $env:CODEQL_LINUX_CONTEXT
}
$contextCandidates += @(
    (Join-Path $projectRoot ".runtime/codeql-linux"),
    (Join-Path $projectRoot "runtime/.runtime/codeql-linux")
)
$resolvedCodeqlContext = $null
foreach ($candidate in $contextCandidates) {
    if (-not [System.IO.Path]::IsPathRooted($candidate)) {
        $candidate = Join-Path $projectRoot $candidate
    }
    $archive = Join-Path $candidate "codeql-bundle-linux64.tar.gz"
    if (Test-Path -LiteralPath $archive -PathType Leaf) {
        $resolvedCodeqlContext = [System.IO.Path]::GetFullPath($candidate)
        break
    }
}
if ($null -eq $resolvedCodeqlContext) {
    throw "Linux CodeQL bundle not found. Pass -CodeqlLinuxContext with a directory containing codeql-bundle-linux64.tar.gz"
}
$env:CODEQL_LINUX_CONTEXT = $resolvedCodeqlContext
Write-Host "Linux CodeQL build context: $resolvedCodeqlContext"

New-Item -ItemType Directory -Force $hostRunRoot | Out-Null
Set-Location $projectRoot

if (-not $SkipBuild) {
    Write-Host "Building the Pi image from the current source..."
    & docker compose --project-directory $projectRoot -p codeql_pi -f $composeFile build app
    if ($LASTEXITCODE -ne 0) { throw "Pi image build failed" }
}

$existingChromaRunning = $false
$existingChromaState = & docker inspect --format "{{.State.Running}}" code_my-chroma-1 2>$null
if ($LASTEXITCODE -eq 0 -and "$existingChromaState".Trim() -eq "true") {
    $existingChromaRunning = $true
    Write-Host "Reusing code_my-chroma-1 through host.docker.internal:8000"
}
else {
    Write-Host "Starting the shared Chroma service..."
    & docker compose --project-directory $projectRoot -p codeql_pi -f $composeFile up -d chroma
    if ($LASTEXITCODE -ne 0) { throw "Chroma startup failed" }
}

$summary = @()
$experiments = foreach ($compaction in $compactionModes) {
    [pscustomobject]@{ Compaction = $compaction; Tool = "files"; Key = $ApiKey1 }
    [pscustomobject]@{ Compaction = $compaction; Tool = "bash"; Key = $ApiKey2 }
}
foreach ($experiment in $experiments) {
    $compaction = $experiment.Compaction
    $toolMode = $experiment.Tool
    Write-Host "Starting single experiment: $compaction/$toolMode"
    $logPath = Join-Path $hostRunRoot "${compaction}_${toolMode}.log"
    $containerOutput = "$containerRunRoot/$compaction/$toolMode"
    $job = Start-Job -Name "pi-${compaction}-${toolMode}" -ArgumentList @(
        $projectRoot, $composeFile, $experiment.Key, $compaction, $toolMode,
        $Model, $MaxIteration, $AblationMode, $task, $containerOutput, $logPath,
        $existingChromaRunning, $PhaseTimeoutSeconds, $RunTimeoutSeconds
    ) -ScriptBlock {
        param(
            $Root, $ComposeFile, $ApiKey, $CompactionMode, $ToolMode,
            $ModelName, $Iterations, $Ablation, $TaskPath, $OutputPath, $LogPath,
            $UseHostChroma, $PhaseTimeout, $RunTimeout
        )
        Set-Location $Root
        $env:PI_API_KEY = $ApiKey
        $env:PI_COMPACTION_MODE = $CompactionMode
        $env:PI_TOOL_MODE = $ToolMode
        $env:PI_TIMEOUT_SECONDS = [string]$PhaseTimeout
        $env:PI_RUN_TIMEOUT_SECONDS = [string]$RunTimeout
        try {
            Write-Output "Launching $CompactionMode/$ToolMode container..."
            $dockerArgs = @(
                "compose", "--project-directory", $Root,
                "-p", "codeql_pi", "-f", $ComposeFile,
                "run", "--rm", "-T", "--no-deps",
                "-e", "PI_API_KEY", "-e", "PI_COMPACTION_MODE", "-e", "PI_TOOL_MODE",
                "-e", "PI_TIMEOUT_SECONDS", "-e", "PI_RUN_TIMEOUT_SECONDS"
            )
            if ($UseHostChroma) {
                $dockerArgs += @("-e", "CHROMA_HOST=host.docker.internal", "-e", "CHROMA_PORT=8000")
            }
            $dockerArgs += @(
                "app", "python", "-m", "src.ql_agent",
                "--agent", "pi", "--model", $ModelName,
                "--task", $TaskPath, "--output-dir", $OutputPath,
                "--ablation-mode", $Ablation, "--no-cache-phase-output",
                "--max-iteration", [string]$Iterations
            )
            & docker @dockerArgs 2>&1 | Tee-Object -FilePath $LogPath
            $code = $LASTEXITCODE
            [pscustomobject]@{
                ResultMarker = "pi-six-mode-result"
                Compaction = $CompactionMode
                Tool = $ToolMode
                ExitCode = $code
                Output = $OutputPath
                Log = $LogPath
            }
        }
        finally {
            Remove-Item Env:PI_API_KEY -ErrorAction SilentlyContinue
        }
    }

    # Stream the one background job so startup failures are visible immediately.
    $captured = @()
    do {
        $newOutput = @(Receive-Job -Job $job)
        if ($newOutput.Count -gt 0) {
            $captured += $newOutput
            $newOutput | Where-Object { -not ($_.PSObject.Properties.Name -contains "ResultMarker") } | ForEach-Object {
                Write-Host "[$($job.Name)] $_"
            }
        }
        if ($job.State -in @("NotStarted", "Running")) { Start-Sleep -Seconds 1 }
    } while ($job.State -in @("NotStarted", "Running"))

    $finalOutput = @(Receive-Job -Job $job)
    $captured += $finalOutput
    $finalOutput | Where-Object { -not ($_.PSObject.Properties.Name -contains "ResultMarker") } | ForEach-Object {
        Write-Host "[$($job.Name)] $_"
    }
    $result = $captured | Where-Object { $_.ResultMarker -eq "pi-six-mode-result" } | Select-Object -Last 1
    if ($null -eq $result) {
        $result = [pscustomobject]@{
            Compaction = $compaction
            Tool = $toolMode
            ExitCode = 1
            Output = ""
            Log = ""
        }
    }
    $summary += $result
    Remove-Job -Job $job -Force
}

Write-Host ""
Write-Host "Six-mode smoke run finished."
$summary | Format-Table Compaction, Tool, ExitCode, Output, Log -AutoSize
Write-Host "Host results: $hostRunRoot"

$failed = @($summary | Where-Object { $_.ExitCode -ne 0 })
if ($failed.Count -gt 0) {
    Write-Error "$($failed.Count) experiment(s) failed. Check the listed log files."
    exit 1
}
exit 0
