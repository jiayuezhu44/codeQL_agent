param(
    [string]$Batch = ("autochecker-original4-continue15-cap78512253-" + (Get-Date -Format "yyyyMMdd-HHmmss")),
    [switch]$Resume
)

$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
$python = "C:\Users\Lenovo\AppData\Local\Programs\Python\Python311\python.exe"
$runner = Join-Path $PSScriptRoot "first_success\run.py"
$source = "first-success-all-20261204-151039-063732"

if (-not $env:FS_AUTOCHECKER_KEY) {
    throw "Set `$env:FS_AUTOCHECKER_KEY directly in this terminal before running the script."
}
if (-not (Test-Path -LiteralPath $python)) {
    throw "Python 3.11 not found: $python"
}

Set-Location -LiteralPath $repo
$arguments = @(
    "-B", $runner,
    "--suite", "python",
    "--methods", "autochecker_metaop",
    "--max-rounds", "30",
    "--continue-failed-from", $source,
    "--global-token-cap", "78512253",
    "--parallel-groups", "1",
    "--batch", $Batch
)
if ($Resume) {
    $arguments += "--resume"
}
& $python @arguments

if ($LASTEXITCODE -ne 0) {
    throw "AutoChecker continuation failed with exit code $LASTEXITCODE."
}

Write-Host "Results: $(Join-Path $repo "output\token\$Batch")"
Write-Host "Generated table and figures: $(Join-Path $repo "output\token\$Batch\report")"
