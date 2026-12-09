param(
    [Parameter(Mandatory=$true)]
    [ValidateSet('rag_atomic_mcp','rag_atomic_no_metaop_mcp')]
    [string]$Mode,
    [string]$Model = 'gpt-5.6-luna',
    [int]$MaxIteration = 5,
    [switch]$KeyFromClipboard,
    [string]$ApiKey
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$prepared = Join-Path $root 'datasets/autochecker_property17/prepared'
if (!(Test-Path (Join-Path $prepared 'rules.csv'))) {
    throw 'Supplement dataset is missing. Run prepare_autochecker_property_cases.py first.'
}

$modelTag = ($Model -replace '[^A-Za-z0-9_.-]', '-').Replace('.', '')
$name = 'autochecker-property17-' + $Mode.Replace('_','-') + '-' + $modelTag + '-' + (Get-Date -Format 'yyyyMMddHHmmss')
$out = Join-Path $root ('output/' + $name)
$provider = Join-Path $out 'provider-config'
$results = Join-Path $out 'results'
New-Item -ItemType Directory -Force $provider, $results | Out-Null

$configHome = if ($env:CODEX_CONFIG_HOME) { $env:CODEX_CONFIG_HOME } else { Join-Path $env:USERPROFILE '.codex' }
py -3.11 scripts/prepare_semgrep_java_provider.py `
    --input-config (Join-Path $configHome 'config.toml') --output-dir $provider --api-env MY_API_KEY
if ($LASTEXITCODE -ne 0) { throw 'Provider export failed' }

if ($PSBoundParameters.ContainsKey('ApiKey')) {
    $key = $ApiKey.Trim()
} elseif ($KeyFromClipboard) {
    $key = ([string](Get-Clipboard -Raw)).Trim()
} else {
    $secret = Read-Host 'API key for this experiment (hidden)' -AsSecureString
    try { $key = [Net.NetworkCredential]::new('', $secret).Password }
    finally { $secret.Dispose() }
}
if ([string]::IsNullOrWhiteSpace($key)) { throw 'Empty API key' }
$env:MY_API_KEY = $key

if ($Mode -eq 'rag_atomic_mcp') {
    & docker run --rm `
        -v "${root}/knowledge_base/chroma_db_java:/app/knowledge_base/chroma_db_java" `
        codeql_agent-app python -c "import chromadb; c=chromadb.PersistentClient(path='/app/knowledge_base/chroma_db_java'); x=c.get_collection('codeql_java_metaops'); assert x.count()>0; print('Java MetaOps:',x.count())"
    if ($LASTEXITCODE -ne 0) { throw 'Java MetaOp collection is missing or empty.' }
}

$preflight = @('run','--rm','-e','CHROMA_HOST=',
    '-e','CHROMA_DB_PATH=/app/knowledge_base/chroma_db_java',
    '-v',($root+'/scripts:/app/scripts:ro'), '-v',($root+'/src:/app/src:ro'),
    '-v',($root+'/knowledge_base/chroma_db_java:/app/knowledge_base/chroma_db_java'),
    '-v',($root+'/runtime/chroma-cache:/home/appuser/.cache/chroma'),
    'codeql_agent-app','python','/app/scripts/check_java_knowledge.py')
if ($Mode -ne 'rag_atomic_mcp') { $preflight += '--no-metaop' }
& docker @preflight
if ($LASTEXITCODE -ne 0) { throw 'Java knowledge preflight failed.' }

$dockerArgs = @('compose','run','-d','--no-deps','--name',$name,
    '-e','MY_API_KEY','-e','CODEX_MODEL_PROVIDER=experiment_key',
    '-e','CHROMA_HOST=','-e','CHROMA_DB_PATH=/app/knowledge_base/chroma_db_java',
    '-e','CODEQL_METAOP_COLLECTION=codeql_java_metaops',
    '-v',($root+'/src:/app/src:ro'), '-v',($root+'/scripts:/app/scripts:ro'),
    '-v',($root+'/datasets:/app/datasets'),
    '-v',($root+'/knowledge_base/chroma_db_java:/app/knowledge_base/chroma_db_java'),
    '-v',($root+'/runtime/chroma-cache:/home/appuser/.cache/chroma'),
    '-v',($results+':/app/output'),
    '-v',($provider+'/config.toml:/home/appuser/.codex/config.toml:ro'),
    'app','python','scripts/run_pilot_experiments.py','--preset','java',
    '--prepared-dir','datasets/autochecker_property17/prepared',
    '--csv','datasets/autochecker_property17/prepared/rules.csv','--all',
    '--modes',$Mode,'--model',$Model,'--max-iteration',[string]$MaxIteration,
    '--workers','1','--stream-logs','--output-dir','/app/output')
& docker @dockerArgs
if ($LASTEXITCODE -ne 0) { throw 'Container launch failed' }

Write-Host "Started: $name"
Write-Host "Results: $results"
Write-Host "Follow logs: docker logs -f $name"
Write-Host 'Dataset: 17 samples in 14 fixed-configuration tasks; Compile MCP is enabled.'
