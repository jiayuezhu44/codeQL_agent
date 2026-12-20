param(
    [string]$Prefix = ("autochecker-failed4-mixed-" + (Get-Date -Format "yyyyMMdd-HHmmss"))
)

$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
$python = "C:\Users\Lenovo\AppData\Local\Programs\Python\Python311\python.exe"
$runner = Join-Path $PSScriptRoot "first_success\run.py"
$outputRoot = Join-Path $repo "output\token"
$originalBatch = "first-success-all-20261204-151039-063732"
$currentBatch = "autochecker-original4-fixed-20261208-181957"
$globalCap = 78512253
$firstThree = @(
    "eval-detected",
    "avoid_hardcoded_config_DEBUG",
    "insecure-request-object-ftp"
)
$fourth = "tainted-code-exec"

if (-not $env:FS_AUTOCHECKER_KEY) {
    throw "Set `$env:FS_AUTOCHECKER_KEY directly in this terminal before running the script."
}
if (-not (Test-Path -LiteralPath $python)) {
    throw "Python 3.11 not found: $python"
}

function Get-MethodRoot([string]$batch) {
    return Join-Path $outputRoot "$batch\python\autochecker_metaop"
}

function Get-ObservedTotal([string]$methodRoot, [string[]]$taskIds) {
    $total = [long]0
    foreach ($taskId in $taskIds) {
        $resultPath = Join-Path $methodRoot "$taskId\result.json"
        if (-not (Test-Path -LiteralPath $resultPath)) {
            throw "Missing result: $resultPath"
        }
        $result = Get-Content -LiteralPath $resultPath -Raw | ConvertFrom-Json
        if ($null -eq $result.observed_total_tokens) {
            throw "Missing observed_total_tokens: $resultPath"
        }
        $total += [long]$result.observed_total_tokens
    }
    return $total
}

function Get-AllObservedTotal([string]$methodRoot) {
    $results = Get-ChildItem -LiteralPath $methodRoot -Directory | ForEach-Object {
        $resultPath = Join-Path $_.FullName "result.json"
        if (Test-Path -LiteralPath $resultPath) {
            Get-Content -LiteralPath $resultPath -Raw | ConvertFrom-Json
        }
    }
    if (-not $results) {
        throw "No result files below $methodRoot"
    }
    return [long](($results | Measure-Object -Property observed_total_tokens -Sum).Sum)
}

function Get-CompletedCount([string]$batch, [string[]]$taskIds) {
    $methodRoot = Get-MethodRoot $batch
    $count = 0
    foreach ($taskId in $taskIds) {
        $resultPath = Join-Path $methodRoot "$taskId\result.json"
        if (Test-Path -LiteralPath $resultPath) {
            $result = Get-Content -LiteralPath $resultPath -Raw | ConvertFrom-Json
            if ($result.status -in @("success", "exhausted")) {
                $count++
            }
        }
    }
    return $count
}

function Invoke-ContinuationPhase(
    [string]$batch,
    [string]$sourceBatch,
    [int]$maxRounds,
    [long]$adjustedCap,
    [string[]]$taskIds
) {
    $attempt = 0
    $maxLaunches = $taskIds.Count + 3
    while ($attempt -lt $maxLaunches) {
        $arguments = @(
            "-B", $runner,
            "--suite", "python",
            "--methods", "autochecker_metaop",
            "--task-ids"
        ) + $taskIds + @(
            "--max-rounds", [string]$maxRounds,
            "--continue-failed-from", $sourceBatch,
            "--global-token-cap", [string]$adjustedCap,
            "--parallel-groups", "1",
            "--batch", $batch
        )
        if ($attempt -gt 0 -or (Test-Path -LiteralPath (Join-Path $outputRoot $batch))) {
            $arguments += "--resume"
        }

        & $python @arguments
        $exitCode = $LASTEXITCODE
        $completed = Get-CompletedCount $batch $taskIds
        Write-Host "Phase ${batch}: $completed/$($taskIds.Count) tasks completed; exit=$exitCode"
        if ($completed -eq $taskIds.Count) {
            return
        }
        if ($exitCode -ne 2) {
            throw "Phase $batch failed with exit code $exitCode."
        }
        Write-Warning "A usage gap triggered the measurement guard. Resuming the next unfinished task; recorded Token totals remain lower bounds."
        $attempt++
    }
    throw "Phase $batch did not complete after $maxLaunches launches."
}

Set-Location -LiteralPath $repo
$originalRoot = Get-MethodRoot $originalBatch
$originalTotal = Get-AllObservedTotal $originalRoot
$originalFirstThree = Get-ObservedTotal $originalRoot $firstThree

# Reserve every original task outside phase 1 so the adjusted cap still
# represents the whole experiment rather than only the selected tasks.
$outsidePhaseOne = $originalTotal - $originalFirstThree
$phaseOneCap = $globalCap - $outsidePhaseOne
$phaseOneBatch = "$Prefix-first3-plus15"
Invoke-ContinuationPhase $phaseOneBatch $currentBatch 45 $phaseOneCap $firstThree

$phaseOneTotal = Get-ObservedTotal (Get-MethodRoot $phaseOneBatch) $firstThree
$phaseOneAddedOverOriginal = $phaseOneTotal - $originalFirstThree

# Phase 2 starts the fourth task from its original 15-round trajectory. Reserve
# all extra Token already spent on the first three continuations.
$phaseTwoCap = $globalCap - $phaseOneAddedOverOriginal
$phaseTwoBatch = "$Prefix-fourth-plus30"
Invoke-ContinuationPhase $phaseTwoBatch $originalBatch 45 $phaseTwoCap @($fourth)

$originalFourth = Get-ObservedTotal $originalRoot @($fourth)
$phaseTwoFourth = Get-ObservedTotal (Get-MethodRoot $phaseTwoBatch) @($fourth)
$combinedObserved = $originalTotal + $phaseOneAddedOverOriginal + ($phaseTwoFourth - $originalFourth)
$summaryDir = Join-Path $outputRoot $Prefix
New-Item -ItemType Directory -Path $summaryDir -Force | Out-Null
$summary = [ordered]@{
    global_token_cap = $globalCap
    original_observed_tokens = $originalTotal
    phase_one_batch = $phaseOneBatch
    phase_one_tasks = $firstThree
    phase_one_added_observed_tokens = $phaseOneAddedOverOriginal
    phase_two_batch = $phaseTwoBatch
    phase_two_task = $fourth
    phase_two_added_observed_tokens = ($phaseTwoFourth - $originalFourth)
    combined_observed_tokens = $combinedObserved
    remaining_observed_budget = ($globalCap - $combinedObserved)
    note = "Totals are lower bounds when any API request lacks usage metadata."
}
$summary | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $summaryDir "combined_budget.json") -Encoding UTF8

$reportScript = Join-Path $PSScriptRoot "report_python_autochecker_continuation.py"
$reportDir = Join-Path $summaryDir "report"
& $python $reportScript `
    --baseline-auto-root $originalRoot `
    --continuation-batch (Join-Path $outputRoot $phaseOneBatch) `
    --continuation-batch (Join-Path $outputRoot $phaseTwoBatch) `
    --output-dir $reportDir
if ($LASTEXITCODE -ne 0) {
    Write-Warning "Experiments completed, but final combined report generation failed with exit code $LASTEXITCODE."
}

Write-Host "All requested continuations finished."
Write-Host "Phase 1: $(Join-Path $outputRoot $phaseOneBatch)"
Write-Host "Phase 2: $(Join-Path $outputRoot $phaseTwoBatch)"
Write-Host "Combined budget: $(Join-Path $summaryDir 'combined_budget.json')"
Write-Host "Combined report: $reportDir"
