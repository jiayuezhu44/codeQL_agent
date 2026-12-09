param(
    [Parameter(Mandatory = $true)]
    [ValidateSet(
        "no_rag",
        "no_rag_no_feedback",
        "rag_atomic",
        "rag_whole",
        "rag_atomic_no_metaop",
        "rag_whole_no_metaop",
        "rag_atomic_mcp",
        "rag_whole_mcp",
        "rag_atomic_no_metaop_mcp",
        "rag_whole_no_metaop_mcp",
        "rag_whole_no_metaop_noql_mcp",
        "rag_whole_noql_mcp"
    )]
    [string]$Mode,

    [int]$FirstRow = 1,
    [int]$LastRow = 20,
    [string]$Model = "gpt-5.6-luna",
    [int]$MaxIteration = 5,
    [string]$Csv = "datasets/ha_selected_30.csv",
    [string]$PreparedDir = "datasets/ha_selected_30/prepared",
    [string]$HostOutputRoot = "output"
)

$ErrorActionPreference = "Stop"
if (Test-Path variable:PSNativeCommandUseErrorActionPreference) {
    $PSNativeCommandUseErrorActionPreference = $false
}

if ($FirstRow -lt 1 -or $LastRow -lt $FirstRow) {
    throw "Invalid row range: $FirstRow..$LastRow"
}

$projectRoot = Split-Path -Parent $PSScriptRoot
$composeFile = Join-Path $projectRoot "docker-compose.yml"
if (-not [System.IO.Path]::IsPathRooted($HostOutputRoot)) {
    $HostOutputRoot = Join-Path $projectRoot $HostOutputRoot
}

$timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$runName = "${Mode}_${FirstRow}-${LastRow}_${timestamp}"
$containerName = "qlcoder_$runName" -replace "[^a-zA-Z0-9_.-]", "_"
$hostOutput = Join-Path $HostOutputRoot $runName
$rows = $FirstRow..$LastRow
$created = $false
$experimentExitCode = 1

try {
    Write-Host "Running mode '$Mode' for examples $FirstRow..$LastRow in $containerName"
    docker compose --project-directory $projectRoot -f $composeFile run --name $containerName app `
        python scripts/run_pilot_experiments.py `
        --csv $Csv `
        --prepared-dir $PreparedDir `
        --rows $rows `
        --modes $Mode `
        --model $Model `
        --max-iteration $MaxIteration `
        --output-dir /app/output
    $experimentExitCode = $LASTEXITCODE
    $created = $true

    New-Item -ItemType Directory -Force $hostOutput | Out-Null
    docker cp "${containerName}:/app/output/." $hostOutput
    Write-Host "Experiment output copied to: $hostOutput"
}
finally {
    if (-not $created) {
        $created = [bool](docker container inspect $containerName 2>$null)
    }
    if ($created) {
        docker rm -f $containerName | Out-Null
    }
}

exit $experimentExitCode
