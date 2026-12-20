param(
    [string]$AutoBatch = "autochecker-failed3-plus15-20261210",
    [string]$OursBatch = "ours-failed2-plus15-20261210"
)

$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
$autoScript = Join-Path $PSScriptRoot "run_autochecker_failed3_plus15.ps1"
$oursScript = Join-Path $PSScriptRoot "run_ours_failed2_plus15.ps1"

if (-not $env:FS_AUTOCHECKER_KEY) {
    throw "Set `$env:FS_AUTOCHECKER_KEY before launching the two terminals."
}
if (-not $env:FS_OURS_PYTHON_KEY) {
    throw "Set `$env:FS_OURS_PYTHON_KEY before launching the two terminals."
}

function Start-ExperimentTerminal([string]$title, [string]$script, [string]$batch) {
    $command = @"
`$host.UI.RawUI.WindowTitle = '$title'
Set-Location -LiteralPath '$repo'
& '$script' -Batch '$batch'
Write-Host ''
Write-Host 'Experiment process ended. Keep this window open for inspection.'
"@
    $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($command))
    Start-Process powershell.exe -WorkingDirectory $repo -ArgumentList @(
        "-NoExit",
        "-NoProfile",
        "-ExecutionPolicy", "Bypass",
        "-EncodedCommand", $encoded
    ) | Out-Null
}

Start-ExperimentTerminal "AutoChecker failed rules +15" $autoScript $AutoBatch
Start-ExperimentTerminal "Ours failed rules +15" $oursScript $OursBatch

Write-Host "Opened two terminals."
Write-Host "AutoChecker batch: $(Join-Path $repo "output\token\$AutoBatch")"
Write-Host "Ours batch:        $(Join-Path $repo "output\token\$OursBatch")"
