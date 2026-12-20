param(
    [string]$Batch = ("ours-failed2-plus15-" + (Get-Date -Format "yyyyMMdd-HHmmss")),
    [switch]$Resume,
    [switch]$PlanOnly
)

$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
$python = "C:\Users\Lenovo\AppData\Local\Programs\Python\Python311\python.exe"
$runner = Join-Path $PSScriptRoot "first_success\run.py"
$outputRoot = Join-Path $repo "output\token"
$sourceBatch = "first-success-all-20261204-151039-063732"
$maxRounds = 30
$taskIds = @(
    "regex_dos",
    "hardcoded-token"
)

if (-not $PlanOnly -and -not $env:FS_OURS_PYTHON_KEY) {
    throw "Set `$env:FS_OURS_PYTHON_KEY in this terminal before running the script."
}
if (-not (Test-Path -LiteralPath $python)) {
    throw "Python 3.11 not found: $python"
}

function Get-CompletedCount {
    $count = 0
    foreach ($taskId in $taskIds) {
        $resultPath = Join-Path $outputRoot "$Batch\python\ours_metaop\$taskId\result.json"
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
$attempt = 0
$maxLaunches = $taskIds.Count + 3
while ($attempt -lt $maxLaunches) {
    $arguments = @(
        "-B", $runner,
        "--suite", "python",
        "--methods", "ours_metaop",
        "--task-ids"
    ) + $taskIds + @(
        "--max-rounds", [string]$maxRounds,
        "--continue-failed-from", $sourceBatch,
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
    Write-Host "Ours: $completed/$($taskIds.Count) tasks completed; exit=$exitCode"
    if ($completed -eq $taskIds.Count) {
        Write-Host "Finished: $(Join-Path $outputRoot $Batch)"
        exit 0
    }
    if ($exitCode -ne 2) {
        throw "Ours continuation failed with exit code $exitCode."
    }
    Write-Warning "A recoverable usage/stream gap stopped the run. Resuming the unfinished task."
    $attempt++
}

throw "Ours continuation did not complete after $maxLaunches launches."
