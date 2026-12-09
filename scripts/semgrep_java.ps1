param(
    [ValidateSet('Prepare','Build','Check','Run')][string]$Action = 'Check',
    [string]$Dataset = 'datasets/semgrep_java_random30_v3',
    [string]$Prepared = 'datasets/semgrep_java_random30_v3/prepared_java_v1',
    [string]$Image = 'codeql-agent-semgrep-java',
    [string]$Model = 'gpt-5.6-luna',
    [ValidateSet('rag_atomic_mcp','rag_atomic_no_metaop_mcp')][string[]]$Modes = @('rag_atomic_no_metaop_mcp','rag_atomic_mcp'),
    [int[]]$Rows = @(1), [switch]$All, [switch]$AllowPartial,
    [ValidateRange(1,20)][int]$Iterations = 5
)
$ErrorActionPreference = 'Stop'
$project = Split-Path -Parent $PSScriptRoot
function Resolve-ProjectPath([string]$value) {
    if ([IO.Path]::IsPathRooted($value)) { return [IO.Path]::GetFullPath($value) }
    return [IO.Path]::GetFullPath((Join-Path $project $value))
}
$datasetPath = Resolve-ProjectPath $Dataset
$preparedPath = Resolve-ProjectPath $Prepared
$knowledge = Join-Path $project 'knowledge_base/chroma_db_java'
$codeMounts = @('-v',($project+'/scripts:/app/scripts:ro'),'-v',($project+'/src:/app/src:ro'))
if ($Action -eq 'Prepare') {
    if (Test-Path -LiteralPath $preparedPath) { throw 'Prepared output already exists; select a new -Prepared directory.' }
    $parent = Split-Path -Parent $preparedPath
    New-Item -ItemType Directory -Force -Path $parent | Out-Null
    $leaf = Split-Path -Leaf $preparedPath
    & docker run --rm @codeMounts -v ($datasetPath+':/input:ro') -v ($parent+':/prepared-parent') $Image python scripts/prepare_semgrep_java.py --dataset /input --output "/prepared-parent/$leaf"
    if ($LASTEXITCODE -ne 0) { throw 'Preparation reported blocked rules. Read preparation_report.json; no rules were replaced.' }
    return
}
if (!(Test-Path -LiteralPath (Join-Path $preparedPath 'rules.csv'))) { throw 'Run Prepare first.' }
if ($Action -eq 'Build') {
    & docker run --rm @codeMounts -v ($preparedPath+':/prepared') $Image python scripts/build_codeql_dbs.py --prepared-dir /prepared
    if ($LASTEXITCODE -ne 0) { throw 'Database build failed. Inspect database_build.log; do not start the experiment.' }
    return
}
$partial = @()
if ($AllowPartial) { $partial = @('--allow-partial') }
& docker run --rm @codeMounts -v ($preparedPath+':/prepared:ro') -v ($knowledge+':/kb-seed:ro') $Image python scripts/check_semgrep_java.py --prepared /prepared --knowledge /kb-seed @partial
if ($LASTEXITCODE -ne 0) { throw 'Preflight failed; experiment not started.' }
if ($Action -eq 'Check') { return }
if ($All -and $PSBoundParameters.ContainsKey('Rows')) { throw 'Choose -All or -Rows.' }
$table = @(Import-Csv (Join-Path $preparedPath 'rules.csv'))
$indices = if ($All) { @(1..$table.Count) } else { @($Rows) }
if (!$indices.Count -or @($indices | Sort-Object -Unique).Count -ne $indices.Count) { throw 'Select unique row numbers.' }
foreach ($i in $indices) { if ($i -lt 1 -or $i -gt $table.Count) { throw "Invalid row $i" } }
if (@($Modes | Sort-Object -Unique).Count -ne $Modes.Count) { throw 'Duplicate modes.' }
if (!$env:MY_API_KEY -and !$env:OPENAI_API_KEY) { throw 'Set MY_API_KEY or OPENAI_API_KEY in this terminal before Run.' }
$configHome = if ($env:CODEX_CONFIG_HOME) { $env:CODEX_CONFIG_HOME } else { Join-Path $env:USERPROFILE '.codex' }
$config = Join-Path $configHome 'config.toml'
if (!(Test-Path -LiteralPath $config)) { throw 'Provider config.toml not found.' }
$batch = Join-Path $project ('output/semgrep-java-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '-' + [guid]::NewGuid().ToString('N').Substring(0,8))
New-Item -ItemType Directory -Path $batch | Out-Null
$configDir = Join-Path $batch 'provider-config'
New-Item -ItemType Directory -Path $configDir | Out-Null
$apiEnv = if ($env:MY_API_KEY) { 'MY_API_KEY' } else { 'OPENAI_API_KEY' }
& docker run --rm @codeMounts -v ($config+':/provider-input.toml:ro') -v ($configDir+':/provider-output') $Image python scripts/prepare_semgrep_java_provider.py --input-config /provider-input.toml --output-dir /provider-output --api-env $apiEnv
if ($LASTEXITCODE -ne 0) { throw 'Provider export failed; experiment not started.' }
$configSnapshot = Join-Path $configDir 'config.toml'
& docker run --rm --security-opt seccomp=unconfined @codeMounts -v ($configSnapshot+':/provider-input.toml:ro') $Image python scripts/check_semgrep_java_provider.py --input-config /provider-input.toml --api-env $apiEnv
if ($LASTEXITCODE -ne 0) { throw 'Provider/runtime preflight failed; experiment not started.' }
# Keep the original knowledge store idle during this snapshot copy.
$seed = Join-Path $batch 'knowledge_snapshot'
Copy-Item -LiteralPath $knowledge -Destination $seed -Recurse
# Validate the actual frozen snapshot, not merely the live source collection names.
$verifyArgs = @('run','--rm') + $codeMounts + @(
    '-v',($seed+':/kb-check'),
    '-v',($project+'/runtime/chroma-cache:/home/appuser/.cache/chroma'),
    '-e','CHROMA_HOST=','-e','CHROMA_DB_PATH=/kb-check',
    $Image,'python','scripts/check_java_knowledge.py')
if ($Modes -notcontains 'rag_atomic_mcp') { $verifyArgs += '--no-metaop' }
& docker @verifyArgs
if ($LASTEXITCODE -ne 0) { throw 'Frozen knowledge snapshot validation failed; no model experiment started.' }
$manifest = [ordered]@{model=$Model;iterations=$Iterations;modes=$Modes;rules=@($indices|ForEach-Object{$table[$_-1].rule_id});prepared=$preparedPath;image=$Image;knowledge_snapshot=$seed}
$manifest | ConvertTo-Json -Depth 5 | Set-Content (Join-Path $batch 'experiment.json') -Encoding utf8
$results = @()
foreach ($i in $indices) {
    $rid = $table[$i-1].rule_id
    $taskPath = Join-Path $preparedPath $rid
    foreach ($mode in $Modes) {
        $out = Join-Path (Join-Path $batch $rid) $mode
        New-Item -ItemType Directory -Force -Path $out | Out-Null
        $containerName = (Split-Path -Leaf $batch) + '-r' + $i + '-' + $mode.Replace('_','-')
        $argsDocker = @('run','--rm','--name',$containerName,'--security-opt','seccomp=unconfined') + $codeMounts + @(
            '-v',($taskPath+':/app/datasets:ro'), '-v',($out+':/app/output'),
            '-v',($seed+':/kb-seed:ro'), '-v',($configSnapshot+':/home/appuser/.codex/config.toml:ro'),
            '-v',($project+'/runtime/chroma-cache:/home/appuser/.cache/chroma'),
            '-e','MY_API_KEY','-e','OPENAI_API_KEY','-e','CODEX_MODEL_PROVIDER=experiment_key',
            '-e','CODEX_HOME=/home/appuser/.codex',
            '-e','EXPERIMENT_OUTPUT_ROOT=/app/output','-e','CHROMA_HOST=',
            '-e','CODEQL_METAOP_COLLECTION=codeql_java_metaops',
            $Image,'python','scripts/run_semgrep_java_isolated.py',
            '--task','/app/datasets/task.json','--output-dir','/app/output',
            '--agent','codex','--model',$Model,'--ablation-mode',$mode,
            '--max-iteration',[string]$Iterations,'--no-cache-phase-output','--use-codeql-compile-mcp')
        Write-Host "Running $rid / $mode"
        Write-Host "Follow logs: docker logs -f $containerName"
        & docker @argsDocker
        $exit = $LASTEXITCODE
        $results += [pscustomobject]@{rule_id=$rid;mode=$mode;exit_code=$exit;output=$out}
        $results | ConvertTo-Json -Depth 5 | Set-Content (Join-Path $batch 'launch_summary.json') -Encoding utf8
    }
}
Write-Host "Results: $batch"
if (@($results | Where-Object exit_code -ne 0).Count) { Write-Warning 'Some tasks failed; inspect their run_status.json files.' }
