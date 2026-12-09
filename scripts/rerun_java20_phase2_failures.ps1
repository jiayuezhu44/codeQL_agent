param(
    [string]$ApiKey,
    [switch]$KeyFromClipboard,
    [string]$Model = 'gpt-5.6-luna'
)

$ErrorActionPreference = 'Stop'
$runner = Join-Path $PSScriptRoot 'run_java20_isolated_key.ps1'

function Start-Experiment {
    param(
        [Parameter(Mandatory)] [string]$Mode,
        [Parameter(Mandatory)] [int[]]$Rows,
        [Parameter(Mandatory)] [string]$Key
    )

    $prefix = 'java20-' + $Mode.Replace('_', '-') + '-'
    $before = @(docker ps -a --format '{{.Names}}')
    if ($LASTEXITCODE -ne 0) { throw 'Unable to list Docker containers.' }

    & $runner -Rows $Rows -Mode $Mode -Model $Model -ApiKey $Key
    if ($LASTEXITCODE -ne 0) { throw "Failed to launch $Mode." }

    $after = @(docker ps -a --format '{{.Names}}')
    if ($LASTEXITCODE -ne 0) { throw 'Unable to list Docker containers after launch.' }
    $container = @(
        $after | Where-Object {
            $_ -notin $before -and $_.StartsWith($prefix) -and -not $_.EndsWith('-auth')
        }
    ) | Select-Object -First 1
    if (-not $container) { throw "Could not identify the new $Mode container." }

    Write-Host "Waiting for $container ..."
    & docker logs -f $container
    if ($LASTEXITCODE -ne 0) { throw "Unable to follow logs for $container." }

    $exitCode = (& docker inspect $container --format '{{.State.ExitCode}}').Trim()
    if ($LASTEXITCODE -ne 0) { throw "Unable to inspect $container." }
    Write-Host "Finished $container (exit code $exitCode)."
}

try {
    if ($PSBoundParameters.ContainsKey('ApiKey')) {
        $ApiKey = $ApiKey.Trim()
    }
    elseif ($KeyFromClipboard) {
        $ApiKey = ([string](Get-Clipboard -Raw)).Trim()
    }
    else {
        $secret = Read-Host 'API key for both reruns (hidden)' -AsSecureString
        try { $ApiKey = [Net.NetworkCredential]::new('', $secret).Password }
        finally { $secret.Dispose() }
    }
    if ([string]::IsNullOrWhiteSpace($ApiKey)) { throw 'Empty API key.' }

    Write-Host 'Rerunning no-MetaOp Phase 2 failures (rows 13,16)...'
    Start-Experiment -Mode 'rag_atomic_no_metaop_mcp' -Rows @(13, 16) -Key $ApiKey

    Write-Host 'Rerunning MetaOp Phase 2 failures (rows 3,4)...'
    Start-Experiment -Mode 'rag_atomic_mcp' -Rows @(3, 4) -Key $ApiKey

    Write-Host 'Both Phase 2 failure reruns are complete.'
}
finally {
    $ApiKey = $null
}
