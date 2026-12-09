param([string]$Model = 'gpt-5.6-luna', [int]$MaxIteration = 5)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $projectRoot
$saved = @{}
foreach ($name in @('MY_API_KEY', 'CODEX_CONFIG_HOME', 'CODEX_MODEL_PROVIDER')) {
    $saved[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
}
$temporary = Join-Path ([IO.Path]::GetTempPath()) ('java20-config-' + [guid]::NewGuid().ToString('N'))
$container = 'java20-atomic-' + (Get-Date -Format 'yyyyMMddHHmmss')
$output = Join-Path $projectRoot ('output/' + $container)
try {
    New-Item -ItemType Directory $temporary | Out-Null
    # Parse existing routing without printing credentials. Copy only the active provider.
    $prepare = @'
import json, os, sys, tomllib
from pathlib import Path
root, target = map(Path, sys.argv[1:])
values = {}
for line in (root / '.env').read_text(encoding='utf-8-sig').splitlines():
    if line.startswith('CODEX_CONFIG_HOME='):
        values['CODEX_CONFIG_HOME'] = line.split('=', 1)[1].strip().strip(chr(34)).strip(chr(39))
home = Path(os.environ.get('CODEX_CONFIG_HOME') or values.get('CODEX_CONFIG_HOME') or str(Path.home()/'.codex')).expanduser()
config = tomllib.loads((home/'config.toml').read_text(encoding='utf-8'))
provider = config['model_provider']
p = dict(config['model_providers'][provider])
p.pop('experimental_bearer_token', None)
p['env_key'] = 'MY_API_KEY'
p['requires_openai_auth'] = False
for key in ('http_headers', 'env_http_headers'):
    if key in p:
        p[key] = {k:v for k,v in p[key].items() if k.lower() not in ('authorization', 'x-api-key', 'api-key')}
def value(v):
    if isinstance(v, bool): return str(v).lower()
    if isinstance(v, str): return json.dumps(v, ensure_ascii=False)
    if isinstance(v, (int, float)): return str(v)
    if isinstance(v, list): return '[' + ', '.join(map(value,v)) + ']'
    if isinstance(v, dict): return '{' + ', '.join(json.dumps(k)+' = '+value(x) for k,x in v.items()) + '}'
    raise TypeError(type(v).__name__)
text = 'model_provider = '+value(provider)+'\n[model_providers.'+value(provider)+']\n'
text += '\n'.join(json.dumps(k)+' = '+value(v) for k,v in p.items())+'\n'
tomllib.loads(text)
(target/'config.toml').write_text(text, encoding='utf-8')
print(provider)
'@
    $provider = $prepare | py -3.11 - $projectRoot $temporary
    if ($LASTEXITCODE -ne 0) { throw 'Failed to prepare temporary provider configuration' }
    $env:CODEX_CONFIG_HOME = $temporary
    $env:CODEX_MODEL_PROVIDER = ($provider | Select-Object -Last 1).Trim()
    $secret = Read-Host 'Enter API key for this experiment (hidden)' -AsSecureString
    $pointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
    try { $env:MY_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointer) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer); $secret.Dispose() }
    if ([string]::IsNullOrWhiteSpace($env:MY_API_KEY)) { throw 'API key must not be empty' }
    # Reuse the verified image; mount updated inputs without rebuilding or restarting dependencies.
    docker image inspect codeql_agent-app --format '{{.Id}}' | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Required existing image codeql_agent-app is missing' }
    docker compose run --no-deps --name $container `
        -e CHROMA_HOST=host.docker.internal -e CHROMA_PORT=8000 `
        -v "${projectRoot}/src:/app/src:ro" `
        -v "${projectRoot}/scripts:/app/scripts:ro" `
        -v "${projectRoot}/datasets:/app/datasets" `
        app python scripts/run_pilot_experiments.py --preset java --csv datasets/autochecker_selected_20_rules.csv --all --modes rag_atomic_no_metaop_mcp --model $Model --max-iteration $MaxIteration --workers 1 --output-dir /app/output
    $runExit = $LASTEXITCODE
    New-Item -ItemType Directory -Force $output | Out-Null
    docker cp "${container}:/app/output/." $output
    if ($LASTEXITCODE -ne 0) { throw "Could not copy results; container retained: $container" }
    docker rm $container | Out-Null
    Write-Host "Results: $output"
    if ($runExit -ne 0) { throw "Experiment exited with code $runExit; inspect saved logs" }
}
finally {
    foreach ($name in $saved.Keys) { [Environment]::SetEnvironmentVariable($name, $saved[$name], 'Process') }
    # This directory contains only the generated routing config, never the API key.
    if (Test-Path -LiteralPath (Join-Path $temporary 'config.toml')) { Remove-Item -LiteralPath (Join-Path $temporary 'config.toml') }
    if (Test-Path -LiteralPath $temporary) { Remove-Item -LiteralPath $temporary }
}
