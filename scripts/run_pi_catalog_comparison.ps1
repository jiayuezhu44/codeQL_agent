param(
    [string]$Model = "gpt-5.6-luna",
    [int]$MaxIteration = 5,
    [string]$Csv = "datasets/ha_selected_30.csv",
    [string]$PreparedDir = "datasets/ha_selected_30/prepared",
    [int[]]$Rows = @(),
    [ValidateSet("native", "off", "priority", "layered")]
    [string]$CompactionMode = "native",
    [int]$MaxTurns = 120,
    [int]$PhaseTimeoutSeconds = 7200,
    [int]$RunTimeoutSeconds = 28800,
    [string]$CodeqlLinuxContext = "",
    [switch]$SkipBuild
)

$ErrorActionPreference = "Stop"
if (Test-Path variable:PSNativeCommandUseErrorActionPreference) {
    $PSNativeCommandUseErrorActionPreference = $false
}
if ([string]::IsNullOrWhiteSpace($env:PI_API_KEY)) {
    throw "PI_API_KEY is not configured in this terminal"
}
if ($MaxTurns -lt 90) {
    throw "MaxTurns must be at least 90: full mode needs 77 sequential Catalog pages"
}
if ($Rows.Count -ne (@($Rows | Select-Object -Unique)).Count -or
    @($Rows | Where-Object { $_ -lt 1 }).Count -gt 0) {
    throw "Rows must contain unique positive CSV row numbers"
}

$projectRoot = Split-Path -Parent $PSScriptRoot
$composeFile = Join-Path $projectRoot "docker-compose.pi.yml"
$runId = Get-Date -Format "yyyyMMdd_HHmmss"
$containerRoot = "/app/output/catalog-comparison/$runId"
$hostRoot = Join-Path $projectRoot "output/pi/catalog-comparison/$runId"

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
$env:CODEQL_LINUX_CONTEXT = $resolvedCodeqlContext

Set-Location $projectRoot
$env:PI_TOOL_MODE = "files"
$env:PI_THINKING_LEVEL = "medium"
$env:PI_COMPACTION_MODE = $CompactionMode
$env:PI_MAX_TURNS = [string]$MaxTurns
$env:PI_TIMEOUT_SECONDS = [string]$PhaseTimeoutSeconds
$env:PI_RUN_TIMEOUT_SECONDS = [string]$RunTimeoutSeconds
$selectionArgs = if ($Rows.Count -gt 0) {
    @("--rows") + @($Rows | ForEach-Object { [string]$_ })
} else {
    @("--all")
}

if (-not $SkipBuild) {
    docker compose --project-directory $projectRoot -p codeql_pi `
        -f $composeFile build app
    if ($LASTEXITCODE -ne 0) { throw "Pi image build failed" }
}
docker compose --project-directory $projectRoot -p codeql_pi `
    -f $composeFile up -d chroma
if ($LASTEXITCODE -ne 0) { throw "Chroma startup failed" }

$results = @()
foreach ($catalogMode in @("full", "compact")) {
    $env:PI_CATALOG_MODE = $catalogMode
    $output = "$containerRoot/$catalogMode"
    Write-Host "Starting Catalog experiment: $catalogMode -> $output"
    docker compose --project-directory $projectRoot -p codeql_pi `
        -f $composeFile run --rm -T --no-deps `
        -e PI_API_KEY -e PI_CATALOG_MODE -e PI_TOOL_MODE `
        -e PI_THINKING_LEVEL -e PI_COMPACTION_MODE -e PI_MAX_TURNS `
        -e PI_TIMEOUT_SECONDS -e PI_RUN_TIMEOUT_SECONDS `
        app python scripts/run_pilot_experiments.py `
        --agent pi --csv $Csv --prepared-dir $PreparedDir $selectionArgs `
        --modes rag_atomic_mcp --model $Model `
        --max-iteration $MaxIteration --workers 1 --output-dir $output
    $results += [pscustomobject]@{
        CatalogMode = $catalogMode
        ExitCode = $LASTEXITCODE
        Output = "$hostRoot/$catalogMode"
    }
}

Write-Host ""
Write-Host "Catalog comparison finished."
$results | Format-Table -AutoSize
Write-Host "Results root: $hostRoot"

if (@($results | Where-Object { $_.ExitCode -ne 0 }).Count -gt 0) {
    Write-Warning "One or both batches contain failed rules; inspect each summary.json. Both groups were still executed."
}
