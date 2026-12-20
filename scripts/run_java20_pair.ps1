param([switch]$CheckOnly)
$ErrorActionPreference = 'Stop'
$previousKey = $env:PI_API_KEY
$failed = @()
try {
    if (!$CheckOnly -and !$previousKey) {
        $secret = Read-Host 'PI API Key' -AsSecureString
        $env:PI_API_KEY = [System.Net.NetworkCredential]::new('', $secret).Password
        if (!$env:PI_API_KEY) { throw 'Missing PI API Key' }
    }
    foreach ($group in 'java20-metaop','java20-no-metaop') {
        try {
            & "$PSScriptRoot/run_pi_quality.ps1" -Group $group -MaxIterations 100 -CheckOnly:$CheckOnly
        } catch {
            Write-Warning "$group failed: $_"
            $failed += $group
        }
    }
} finally {
    $env:PI_API_KEY = $previousKey
}
if ($failed.Count) { throw "Failed groups: $($failed -join ', ')" }
