param(
    [string]$Key56NoMetaop,
    [string]$Key56Metaop,
    [string]$Key6NoMetaop,
    [string]$Key6Metaop,
    [int]$StaggerSeconds = 30
)

$ErrorActionPreference = 'Stop'
if ($StaggerSeconds -lt 0) { throw 'StaggerSeconds must be non-negative.' }
$runner = Join-Path $PSScriptRoot 'run_java20_isolated_key.ps1'

function Read-ExperimentKey([string]$Label) {
    $secret = Read-Host "API key for $Label (hidden)" -AsSecureString
    try {
        $key = [Net.NetworkCredential]::new('', $secret).Password.Trim()
    }
    finally {
        $secret.Dispose()
    }
    if ([string]::IsNullOrWhiteSpace($key)) { throw "Empty API key for $Label." }
    return $key
}

$experiments = @(
    [pscustomobject]@{ Label='gpt-5.6-luna / no MetaOp'; Model='gpt-5.6-luna'; Mode='rag_atomic_no_metaop_mcp'; Key=$Key56NoMetaop },
    [pscustomobject]@{ Label='gpt-5.6-luna / MetaOp';    Model='gpt-5.6-luna'; Mode='rag_atomic_mcp';           Key=$Key56Metaop },
    [pscustomobject]@{ Label='gpt-6-luna / no MetaOp';   Model='gpt-6-luna';   Mode='rag_atomic_no_metaop_mcp'; Key=$Key6NoMetaop },
    [pscustomobject]@{ Label='gpt-6-luna / MetaOp';      Model='gpt-6-luna';   Mode='rag_atomic_mcp';           Key=$Key6Metaop }
)

try {
    foreach ($experiment in $experiments) {
        if ([string]::IsNullOrWhiteSpace($experiment.Key)) {
            $experiment.Key = Read-ExperimentKey $experiment.Label
        }
        else {
            $experiment.Key = $experiment.Key.Trim()
        }
    }
    if (@($experiments.Key | Sort-Object -Unique).Count -ne $experiments.Count) {
        throw 'Provide four distinct API keys.'
    }

    for ($index = 0; $index -lt $experiments.Count; $index++) {
        $experiment = $experiments[$index]
        Write-Host "Launching $($experiment.Label)..."
        try {
            & $runner -All -Mode $experiment.Mode -Model $experiment.Model -ApiKey $experiment.Key
            if ($LASTEXITCODE -ne 0) {
                Write-Warning "Launch failed for $($experiment.Label)."
            }
        }
        catch {
            Write-Warning "Launch failed for $($experiment.Label): $($_.Exception.Message)"
        }
        if ($index -lt $experiments.Count - 1 -and $StaggerSeconds -gt 0) {
            Write-Host "Waiting $StaggerSeconds seconds before the next launch..."
            Start-Sleep -Seconds $StaggerSeconds
        }
    }
    Write-Host 'Four-way launch sequence finished. Check docker ps for running containers.'
}
finally {
    foreach ($experiment in $experiments) { $experiment.Key = $null }
}
