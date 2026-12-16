param(
    [Parameter(Mandatory = $true)]
    [string]$ApiKeyFiles,
    [Parameter(Mandatory = $true)]
    [string]$ApiKeyBash,
    [string]$Model = "gpt-5.6-luna",
    [int]$MaxTurns = 120,
    [int]$PhaseTimeoutSeconds = 7200,
    [int]$RunTimeoutSeconds = 604800,
    [string]$CodeqlLinuxContext = "",
    [switch]$SkipBuild
)

$ErrorActionPreference = "Stop"
if (Test-Path variable:PSNativeCommandUseErrorActionPreference) {
    $PSNativeCommandUseErrorActionPreference = $false
}
if ([string]::IsNullOrWhiteSpace($ApiKeyFiles) -or
    [string]::IsNullOrWhiteSpace($ApiKeyBash)) {
    throw "Both API keys must be non-empty"
}
if ($MaxTurns -lt 90) {
    throw "MaxTurns must be at least 90: Full Catalog needs 77 sequential pages"
}

$projectRoot = Split-Path -Parent $PSScriptRoot
$composeFile = Join-Path $projectRoot "docker-compose.pi.yml"
$runId = Get-Date -Format "yyyyMMdd_HHmmss"
$containerRoot = "/app/output/full-catalog-29/$runId"
$hostRoot = Join-Path $projectRoot "output/pi/full-catalog-29/$runId"
$rows = @(1..30 | Where-Object { $_ -ne 5 })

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
    if (Test-Path -LiteralPath (Join-Path $candidate "codeql-bundle-linux64.tar.gz") -PathType Leaf) {
        $resolvedCodeqlContext = [System.IO.Path]::GetFullPath($candidate)
        break
    }
}
if ($null -eq $resolvedCodeqlContext) {
    throw "Linux CodeQL bundle not found; pass -CodeqlLinuxContext"
}

Set-Location $projectRoot
$env:CODEQL_LINUX_CONTEXT = $resolvedCodeqlContext
if (-not $SkipBuild) {
    docker compose --project-directory $projectRoot -p codeql_pi `
        -f $composeFile build app
    if ($LASTEXITCODE -ne 0) { throw "Pi image build failed" }
}
docker compose --project-directory $projectRoot -p codeql_pi `
    -f $composeFile up -d chroma
if ($LASTEXITCODE -ne 0) { throw "Chroma startup failed" }

$jobs = @(
    [pscustomobject]@{ Tool = "files"; Key = $ApiKeyFiles },
    [pscustomobject]@{ Tool = "bash"; Key = $ApiKeyBash }
) | ForEach-Object {
    $group = $_
    Start-Job -Name "pi-full-$($group.Tool)" -ArgumentList @(
        $projectRoot, $composeFile, $resolvedCodeqlContext, $group.Key,
        $group.Tool, $Model, $MaxTurns, $PhaseTimeoutSeconds,
        $RunTimeoutSeconds, $containerRoot, $hostRoot, $rows
    ) -ScriptBlock {
        param(
            $Root, $ComposeFile, $LinuxContext, $ApiKey, $ToolMode,
            $ModelName, $TurnLimit, $PhaseTimeout, $RunTimeout,
            $ContainerRoot, $HostRoot, $Rows
        )
        Set-Location $Root
        $env:CODEQL_LINUX_CONTEXT = $LinuxContext
        $env:PI_API_KEY = $ApiKey
        $env:PI_CATALOG_MODE = "full"
        $env:PI_TOOL_MODE = $ToolMode
        $env:PI_THINKING_LEVEL = "medium"
        $env:PI_MAX_TURNS = [string]$TurnLimit
        $env:PI_TIMEOUT_SECONDS = [string]$PhaseTimeout
        $env:PI_RUN_TIMEOUT_SECONDS = [string]$RunTimeout
        $groupResults = @()
        try {
            foreach ($compaction in @("native", "priority", "layered")) {
                $env:PI_COMPACTION_MODE = $compaction
                $modeOutput = "$ContainerRoot/$ToolMode/$compaction"
                Write-Output "[$ToolMode] starting $compaction; output=$modeOutput"
                foreach ($row in $Rows) {
                    $attempt = 0
                    do {
                        $attempt++
                        $output = "$modeOutput/row-$row"
                        Write-Output "[$ToolMode/$compaction] row=$row attempt=$attempt"
                        $dockerArgs = @(
                            "compose", "--project-directory", $Root,
                            "-p", "codeql_pi", "-f", $ComposeFile,
                            "run", "--rm", "-T", "--no-deps",
                            "-e", "PI_API_KEY", "-e", "PI_CATALOG_MODE",
                            "-e", "PI_TOOL_MODE", "-e", "PI_THINKING_LEVEL",
                            "-e", "PI_COMPACTION_MODE", "-e", "PI_MAX_TURNS",
                            "-e", "PI_TIMEOUT_SECONDS", "-e", "PI_RUN_TIMEOUT_SECONDS",
                            "app", "python", "scripts/run_pilot_experiments.py",
                            "--agent", "pi", "--csv", "datasets/ha_selected_30.csv",
                            "--prepared-dir", "datasets/ha_selected_30/prepared",
                            "--row", [string]$row,
                            "--modes", "rag_atomic_mcp", "--model", $ModelName,
                            "--max-iteration", "0", "--workers", "1",
                            "--output-dir", $output
                        )
                        & docker @dockerArgs
                        $rowExitCode = $LASTEXITCODE
                        if ($rowExitCode -ne 0) {
                            Write-Output "[$ToolMode/$compaction] row=$row failed; retrying until success"
                            Start-Sleep -Seconds 5
                        }
                    } while ($rowExitCode -ne 0)
                }
                $groupResults += [pscustomobject]@{
                    Tool = $ToolMode
                    Compaction = $compaction
                    ExitCode = 0
                    Output = "$HostRoot/$ToolMode/$compaction"
                }
            }
        }
        finally {
            Remove-Item Env:PI_API_KEY -ErrorAction SilentlyContinue
        }
        $groupResults
    }
}

Write-Host "Started parallel groups: files and bash"
Write-Host "29 rows: all rows except corrupted filter-with-is-safe (row 5)"
Write-Host "Iteration policy: until success; press Ctrl+C to cancel"
Write-Host "Results root: $hostRoot"

$captured = @()
while (@($jobs | Where-Object { $_.State -in @("NotStarted", "Running") }).Count -gt 0) {
    foreach ($job in $jobs) {
        $newOutput = @(Receive-Job -Job $job)
        if ($newOutput.Count -gt 0) {
            $captured += $newOutput
            $newOutput | ForEach-Object { Write-Host "[$($job.Name)] $_" }
        }
    }
    Start-Sleep -Seconds 1
}
foreach ($job in $jobs) {
    $captured += @(Receive-Job -Job $job)
}
$results = @($captured | Where-Object {
    $_.PSObject.Properties.Name -contains "ExitCode"
})
$results | Format-Table Tool, Compaction, ExitCode, Output -AutoSize
$failedJobs = @($jobs | Where-Object { $_.State -ne "Completed" })
Remove-Job -Job $jobs -Force
if ($failedJobs.Count -gt 0 -or @($results | Where-Object { $_.ExitCode -ne 0 }).Count -gt 0) {
    exit 1
}
