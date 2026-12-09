param([switch]$All, [int[]]$Rows, [switch]$AuthOnly, [switch]$KeyFromClipboard, [string]$ApiKey,
    [string]$DatasetPath = 'datasets', [string]$Model = 'gpt-5.6-luna',
    [ValidateSet('rag_atomic_mcp','rag_atomic_no_metaop_mcp','rag_whole_no_metaop_mcp')]
    [string]$Mode = 'rag_atomic_no_metaop_mcp')
$ErrorActionPreference = 'Stop'
if ($All -and $Rows) { throw 'Use either -All or -Rows, not both.' }
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$datasetRoot = if ([IO.Path]::IsPathRooted($DatasetPath)) {
    $DatasetPath
}
else {
    Join-Path $root $DatasetPath
}
$datasetRoot = [IO.Path]::GetFullPath($datasetRoot)
if (-not (Test-Path -LiteralPath (Join-Path $datasetRoot 'autochecker_selected_20_rules.csv') -PathType Leaf)) {
    throw "Dataset root is incomplete: $datasetRoot"
}
$modelTag = ($Model -replace '[^A-Za-z0-9_.-]', '-').Replace('.', '')
$name = 'java20-' + $Mode.Replace('_','-') + '-' + $modelTag + '-' + (Get-Date -Format 'yyyyMMddHHmmss')
$out = Join-Path $root ('output/' + $name)
$configDir = Join-Path $out 'provider-config'
$results = Join-Path $out 'results'
New-Item -ItemType Directory -Force $configDir, $results | Out-Null
$saved = @{}
foreach ($k in @('MY_API_KEY','CODEX_CONFIG_HOME','CODEX_MODEL_PROVIDER')) {
    $saved[$k] = [Environment]::GetEnvironmentVariable($k, 'Process')
}
try {
    $prepare = @'
import json, os, sys, tomllib
from pathlib import Path
home = Path(os.environ.get('CODEX_CONFIG_HOME') or str(Path.home()/'.codex'))
c = tomllib.loads((home/'config.toml').read_text(encoding='utf-8'))
original = c['model_providers'][c['model_provider']]
p = {k: original[k] for k in ('name','base_url','wire_api') if k in original}
p.update(env_key='MY_API_KEY', requires_openai_auth=False)
lines = ['model_provider = "experiment_key"', '[model_providers.experiment_key]']
lines += [k+' = '+json.dumps(v) for k,v in p.items()]
text = chr(10).join(lines)+chr(10)
tomllib.loads(text)
Path(sys.argv[1], 'config.toml').write_text(text, encoding='utf-8')
'@
    $prepare | py -3.11 - $configDir
    if ($LASTEXITCODE -ne 0) { throw 'Provider configuration failed' }
    $env:CODEX_CONFIG_HOME = $configDir
    $env:CODEX_MODEL_PROVIDER = 'experiment_key'
    if ($PSBoundParameters.ContainsKey('ApiKey')) {
        $env:MY_API_KEY = $ApiKey.Trim()
    }
    elseif ($KeyFromClipboard) {
        $env:MY_API_KEY = ([string](Get-Clipboard -Raw)).Trim()
    }
    else {
        $secret = Read-Host 'API key for this experiment (hidden)' -AsSecureString
        try { $env:MY_API_KEY = [Net.NetworkCredential]::new('', $secret).Password }
        finally { $secret.Dispose() }
    }
    if ([string]::IsNullOrWhiteSpace($env:MY_API_KEY)) { throw 'Empty API key' }
    if ($env:MY_API_KEY.Length -le 1 -or @($env:MY_API_KEY.ToCharArray() | Where-Object { [char]::IsControl($_) -or [char]::IsWhiteSpace($_) }).Count -gt 0) {
        throw 'Invalid key input: too short or contains control/whitespace characters. Paste the full key using the terminal Paste action.'
    }
    Write-Host ('Key received: ' + $env:MY_API_KEY.Length + ' characters (content hidden). Checking authentication...')
    if ($Mode -eq 'rag_atomic_mcp') {
        & docker run --rm `
            -v "${root}/knowledge_base/chroma_db_java:/app/knowledge_base/chroma_db_java" `
            codeql_agent-app python -c "import chromadb; c=chromadb.PersistentClient(path='/app/knowledge_base/chroma_db_java'); x=c.get_collection('codeql_java_metaops'); assert x.count()>0; print('Java MetaOps:',x.count())"
        if ($LASTEXITCODE -ne 0) { throw 'Java MetaOp collection codeql_java_metaops is missing or empty; import the built MetaOps before running.' }
    }
    $preflight = @('run','--rm','-e','CHROMA_HOST=',
        '-e','CHROMA_DB_PATH=/app/knowledge_base/chroma_db_java',
        '-v',($root+'/scripts:/app/scripts:ro'),
        '-v',($root+'/src:/app/src:ro'),
        '-v',($root+'/knowledge_base/chroma_db_java:/app/knowledge_base/chroma_db_java'),
        '-v',($root+'/runtime/chroma-cache:/home/appuser/.cache/chroma'),
        'codeql_agent-app','python','/app/scripts/check_java_knowledge.py')
    if ($Mode -ne 'rag_atomic_mcp') { $preflight += '--no-metaop' }
    & docker @preflight
    if ($LASTEXITCODE -ne 0) { throw 'Java knowledge preflight failed; experiment was not started.' }
    $checkName = $name + '-auth'
    & docker compose run --rm --no-deps --name $checkName -e MY_API_KEY app codex exec --skip-git-repo-check --sandbox read-only -m $Model 'Reply only OK. Do not use tools.'
    if ($LASTEXITCODE -ne 0) { throw 'Authentication/model check failed; experiment was not started.' }
    if ($AuthOnly) { Write-Host 'Authentication/model check passed. No experiment started.'; return }
    $selection = if ($All) {
        @('--all')
    }
    elseif ($Rows) {
        @('--rows') + @($Rows | ForEach-Object { [string]$_ })
    }
    else {
        @('--rows','1')
    }
    $dockerArgs = @('compose','run','-d','--no-deps','--name',$name,
        '-e','MY_API_KEY','-e','CODEX_MODEL_PROVIDER=experiment_key',
        '-e','CHROMA_HOST=','-e','CHROMA_DB_PATH=/app/knowledge_base/chroma_db_java',
        '-e','CODEQL_METAOP_COLLECTION=codeql_java_metaops')
    $dockerArgs += @('-v', ($root+'/src:/app/src:ro'),
        '-v', ($root+'/scripts:/app/scripts:ro'),
        '-v', ($datasetRoot+':/app/datasets'),
        '-v', ($root+'/knowledge_base/chroma_db_java:/app/knowledge_base/chroma_db_java'),
        '-v', ($root+'/runtime/chroma-cache:/home/appuser/.cache/chroma'),
        '-v', ($results+':/app/output'),
        'app','python','scripts/run_pilot_experiments.py','--preset','java',
        '--csv','datasets/autochecker_selected_20_rules.csv')
    $dockerArgs += $selection
    $dockerArgs += @('--modes',$Mode,'--model',$Model,
        '--max-iteration','5','--workers','1','--output-dir','/app/output')
    & docker @dockerArgs
    if ($LASTEXITCODE -ne 0) { throw 'Container launch failed' }
    Write-Host "Results: $results"
    Write-Host "Follow logs: docker logs -f $name"
    Write-Host "Model: $Model; mode: $Mode; dataset: $datasetRoot; all selected tasks: $All; rows: $($Rows -join ',')"
}
finally {
    foreach ($k in $saved.Keys) { [Environment]::SetEnvironmentVariable($k,$saved[$k],'Process') }
    # Keep the non-secret configuration available throughout the container lifetime.
}
