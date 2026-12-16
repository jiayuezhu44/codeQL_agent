param(
    [Parameter(Mandatory = $true)]
    [string]$ApiKey,
    [Parameter(Mandatory = $true)]
    [ValidateSet("native", "priority", "layered")]
    [string]$CompactionMode,
    [ValidateSet("files", "bash")]
    [string]$ToolMode = "files",
    [string]$ExperimentId = "full-catalog-29",
    [string]$Model = "gpt-5.6-luna",
    [int]$MaxTurns = 120,
    [int]$PhaseTimeoutSeconds = 7200,
    [int]$RunTimeoutSeconds = 604800,
    [string]$CodeqlLinuxContext = "",
    [switch]$ReverseRows,
    [switch]$Build
)

$ErrorActionPreference = "Stop"
if (Test-Path variable:PSNativeCommandUseErrorActionPreference) {
    $PSNativeCommandUseErrorActionPreference = $false
}
if ([string]::IsNullOrWhiteSpace($ApiKey)) {
    throw "ApiKey must be non-empty"
}
if ($MaxTurns -lt 90) {
    throw "MaxTurns must be at least 90: Full Catalog needs 77 sequential pages"
}
if ($ExperimentId -notmatch '^[A-Za-z0-9_.-]+$') {
    throw "ExperimentId may contain only letters, digits, dot, underscore and hyphen"
}

$projectRoot = Split-Path -Parent $PSScriptRoot
$composeFile = Join-Path $projectRoot "docker-compose.pi.yml"
$containerRoot = "/app/output/$ExperimentId/$ToolMode/$CompactionMode"
$hostRoot = Join-Path $projectRoot "output/pi/$ExperimentId/$ToolMode/$CompactionMode"
$rows = @(1..30 | Where-Object { $_ -ne 5 })
if ($ReverseRows) {
    $rows = @($rows | Sort-Object -Descending)
}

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
$env:PI_API_KEY = $ApiKey
$env:PI_CATALOG_MODE = "full"
$env:PI_TOOL_MODE = $ToolMode
$env:PI_THINKING_LEVEL = "medium"
$env:PI_COMPACTION_MODE = $CompactionMode
$env:PI_MAX_TURNS = [string]$MaxTurns
$env:PI_TIMEOUT_SECONDS = [string]$PhaseTimeoutSeconds
$env:PI_RUN_TIMEOUT_SECONDS = [string]$RunTimeoutSeconds

try {
    if ($Build) {
        docker compose --project-directory $projectRoot -p codeql_pi `
            -f $composeFile build app
        if ($LASTEXITCODE -ne 0) { throw "Pi image build failed" }
    }
    docker compose --project-directory $projectRoot -p codeql_pi `
        -f $composeFile up -d chroma
    if ($LASTEXITCODE -ne 0) { throw "Chroma startup failed" }

    Write-Host "Starting $CompactionMode/$ToolMode in its own app containers"
    Write-Host "Catalog: full-fidelity, safe 10-entry pages"
    $rowOrder = if ($ReverseRows) { "30 -> 1" } else { "1 -> 30" }
    Write-Host "Rows: 29 (excluding corrupted row 5), order $rowOrder; iterations: until success"
    Write-Host "Output: $hostRoot"

    foreach ($row in $rows) {
        $attempt = 0
        do {
            $attempt++
            $output = "$containerRoot/row-$row"
            Write-Host "[$CompactionMode/$ToolMode] row=$row attempt=$attempt"
            $dockerArgs = @(
                "compose", "--project-directory", $projectRoot,
                "-p", "codeql_pi", "-f", $composeFile,
                "run", "--rm", "-T", "--no-deps",
                "-e", "PI_API_KEY", "-e", "PI_CATALOG_MODE",
                "-e", "PI_TOOL_MODE", "-e", "PI_THINKING_LEVEL",
                "-e", "PI_COMPACTION_MODE", "-e", "PI_MAX_TURNS",
                "-e", "PI_TIMEOUT_SECONDS", "-e", "PI_RUN_TIMEOUT_SECONDS",
                "app", "python", "scripts/run_pilot_experiments.py",
                "--agent", "pi", "--csv", "datasets/ha_selected_30.csv",
                "--prepared-dir", "datasets/ha_selected_30/prepared",
                "--row", [string]$row,
                "--modes", "rag_atomic_mcp", "--model", $Model,
                "--max-iteration", "0", "--workers", "1",
                "--output-dir", $output
            )
            & docker @dockerArgs
            $exitCode = $LASTEXITCODE
            if ($exitCode -ne 0) {
                Write-Warning "Row $row failed; retrying in 5 seconds. Press Ctrl+C to stop."
                Start-Sleep -Seconds 5
            }
        } while ($exitCode -ne 0)
    }
    Write-Host "All 29 rules succeeded for $CompactionMode/$ToolMode"
}
finally {
    Remove-Item Env:PI_API_KEY -ErrorAction SilentlyContinue
}
