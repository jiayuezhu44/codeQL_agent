param(
    [ValidateSet('python','java','all')][string]$Suite = 'all',
    [ValidateRange(1,15)][int]$MaxRounds = 15,
    [ValidateRange(1,5)][int]$ParallelGroups = 5,
    [switch]$CheckOnly,
    [switch]$PlanOnly,
    [string[]]$Methods,
    [int]$LimitTasks = 0,
    [string]$Batch,
    [switch]$Resume
)
$ErrorActionPreference = 'Stop'
if (Test-Path variable:PSNativeCommandUseErrorActionPreference) {
    $PSNativeCommandUseErrorActionPreference = $false
}
$python = Join-Path $env:LOCALAPPDATA 'Programs/Python/Python311/python.exe'
if (!(Test-Path -LiteralPath $python)) {
    $python = (Get-Command python -ErrorAction Stop).Source
}
$arguments = @((Join-Path $PSScriptRoot 'first_success/run.py'), '--suite', $Suite,
               '--max-rounds', [string]$MaxRounds, '--parallel-groups', [string]$ParallelGroups)
if ($CheckOnly) { $arguments += '--check-only' }
if ($PlanOnly) { $arguments += '--plan-only' }
if ($Methods) { $arguments += '--methods'; $arguments += $Methods }
if ($LimitTasks -gt 0) { $arguments += @('--limit-tasks', [string]$LimitTasks) }
if ($Batch) { $arguments += @('--batch', $Batch) }
if ($Resume) { $arguments += '--resume' }
& $python @arguments
if ($LASTEXITCODE -ne 0) { throw "First-success runner exited with code $LASTEXITCODE. See the printed log path." }
