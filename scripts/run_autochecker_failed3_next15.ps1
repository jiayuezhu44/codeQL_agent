param(
    [string]$Batch = ("autochecker-failed3-next15-" + (Get-Date -Format "yyyyMMdd-HHmmss")),
    [string]$SourceBatch = "autochecker-failed3-plus15-20261210",
    [ValidateRange(1, 120)]
    [int]$MaxRounds = 75,
    [switch]$Resume,
    [switch]$PlanOnly
)

$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
$python = "C:\Users\Lenovo\AppData\Local\Programs\Python\Python311\python.exe"
$runner = Join-Path $PSScriptRoot "first_success\run.py"
$reporter = Join-Path $PSScriptRoot "report_python_autochecker_continuation.py"
$outputRoot = Join-Path $repo "output\token"
$mergedIndex = Join-Path $outputRoot "latest-python-comparison-20261210\merged_autochecker_index.json"
$targetAllRuleTokenCap = [long]78512253
$taskIds = @(
    "eval-detected",
    "avoid_hardcoded_config_DEBUG",
    "insecure-request-object-ftp"
)

if (-not $PlanOnly -and -not $env:FS_AUTOCHECKER_KEY) {
    throw "Set `$env:FS_AUTOCHECKER_KEY in this terminal before running the script."
}
if (-not (Test-Path -LiteralPath $python)) {
    throw "Python 3.11 not found: $python"
}
if (-not (Test-Path -LiteralPath $mergedIndex)) {
    throw "Missing merged AutoChecker index: $mergedIndex"
}

function Get-ObservedTokens([string]$resultPath) {
    $result = Get-Content -LiteralPath $resultPath -Raw | ConvertFrom-Json
    if ($null -eq $result.observed_total_tokens) {
        throw "Missing observed_total_tokens: $resultPath"
    }
    return [long]$result.observed_total_tokens
}

$outsideSelectedTokens = [long]0
$index = Get-Content -LiteralPath $mergedIndex -Raw | ConvertFrom-Json
foreach ($entry in $index) {
    if ($entry.task_id -notin $taskIds) {
        $outsideSelectedTokens += Get-ObservedTokens $entry.source
    }
}
$adjustedGlobalCap = $targetAllRuleTokenCap - $outsideSelectedTokens
if ($adjustedGlobalCap -le 0) {
    throw "No Token budget remains after reserving non-selected rules."
}

function Get-CompletedCount {
    $count = 0
    foreach ($taskId in $taskIds) {
        $resultPath = Join-Path $outputRoot "$Batch\python\autochecker_metaop\$taskId\result.json"
        if (Test-Path -LiteralPath $resultPath) {
            $result = Get-Content -LiteralPath $resultPath -Raw | ConvertFrom-Json
            if ($result.status -in @("success", "exhausted")) {
                $count++
            }
        }
    }
    return $count
}

Set-Location -LiteralPath $repo
Write-Host "Target all-rule Token cap: $targetAllRuleTokenCap"
Write-Host "Reserved Token for the other 26 rules: $outsideSelectedTokens"
Write-Host "Runner cap for the selected 3 rules: $adjustedGlobalCap"
Write-Host "Continuation: source batch -> $MaxRounds cumulative rounds"

$attempt = 0
$maxLaunches = $taskIds.Count + 3
while ($attempt -lt $maxLaunches) {
    $arguments = @(
        "-B", $runner,
        "--suite", "python",
        "--methods", "autochecker_metaop",
        "--task-ids"
    ) + $taskIds + @(
        "--max-rounds", [string]$MaxRounds,
        "--continue-failed-from", $SourceBatch,
        "--global-token-cap", [string]$adjustedGlobalCap,
        "--parallel-groups", "1",
        "--batch", $Batch
    )
    if ($PlanOnly) {
        $arguments += "--plan-only"
    }
    if ($Resume -or $attempt -gt 0 -or (Test-Path -LiteralPath (Join-Path $outputRoot $Batch))) {
        $arguments += "--resume"
    }

    & $python @arguments
    $exitCode = $LASTEXITCODE
    if ($PlanOnly) {
        exit $exitCode
    }

    $completed = Get-CompletedCount
    Write-Host "AutoChecker: $completed/$($taskIds.Count) tasks completed; exit=$exitCode"
    if ($completed -eq $taskIds.Count) {
        break
    }
    if ($exitCode -ne 2) {
        throw "AutoChecker continuation failed with exit code $exitCode."
    }
    Write-Warning "A recoverable usage/stream gap stopped the run. Resuming the unfinished task."
    $attempt++
}

if ((Get-CompletedCount) -ne $taskIds.Count) {
    throw "AutoChecker continuation did not complete after $maxLaunches launches."
}

$reportDir = Join-Path $outputRoot "$Batch\report"
& $python $reporter `
    --continuation-batch (Join-Path $outputRoot "autochecker-failed4-mixed-20261208-first3-plus15") `
    --continuation-batch (Join-Path $outputRoot "autochecker-failed4-mixed-20261208-fourth-plus30") `
    --continuation-batch (Join-Path $outputRoot "autochecker-failed3-plus15-20261210") `
    --continuation-batch (Join-Path $outputRoot $Batch) `
    --output-dir $reportDir `
    --skip-images
if ($LASTEXITCODE -ne 0) {
    throw "Experiment completed, but merged report generation failed with exit code $LASTEXITCODE."
}

Write-Host "Finished: $(Join-Path $outputRoot $Batch)"
Write-Host "Merged report: $reportDir"
