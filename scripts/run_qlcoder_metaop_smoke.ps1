param([string]$Cve='CVE-2025-1584')
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
Set-Location $root
if (!$env:MY_API_KEY) { throw 'Set MY_API_KEY in this terminal.' }
$name='qlcoder-ours-metaop-smoke-'+(Get-Date -Format 'yyyyMMddHHmmss')
$out=Join-Path $root ('output/QLCoder/'+$name)
$provider=Join-Path $out 'provider-config'
$configHome=if($env:CODEX_CONFIG_HOME){$env:CODEX_CONFIG_HOME}else{Join-Path $env:USERPROFILE '.codex'}
New-Item -ItemType Directory -Path $out | Out-Null
py -3.11 scripts/prepare_semgrep_java_provider.py --input-config (Join-Path $configHome 'config.toml') --output-dir $provider --api-env MY_API_KEY
if($LASTEXITCODE -ne 0){throw 'Provider export failed'}
$source=[IO.Path]::GetFullPath((Join-Path $root '../other_file/article/QLCoder/qlcoder'))
Write-Host "Results: $out"
Write-Host "Follow logs: docker logs -f $name"
$dockerArgs=@('run','--name',$name,'--security-opt','seccomp=unconfined',
    '--network','container:codeql_qlcoder-chroma-1',
    '-e','MY_API_KEY','-e','CODEX_MODEL_PROVIDER=experiment_key',
    '-e','CODEX_HOME=/home/appuser/.codex',
    '-e','CHROMA_HOST=127.0.0.1','-e','CHROMA_PORT=8000','-e','CHROMA_AUTH_TOKEN=test',
    '-e','CODEQL_METAOP_COLLECTION=codeql_java_metaops',
    '-e','EXPERIMENT_OUTPUT_ROOT=/app/output',
    '-v',($root+'/src:/app/src:ro'),'-v',($root+'/scripts:/app/scripts:ro'),
    '-v',($source+':/qlcoder'),'-v',($out+':/app/output'),
    '-v',($provider+'/config.toml:/home/appuser/.codex/config.toml:ro'),
    '-v',($root+'/runtime/chroma-cache:/home/appuser/.cache/chroma'),
    'codeql_agent-qlcoder:latest','python','-u','scripts/run_QLCoder_experiments.py',
    '--qlcoder-root','/qlcoder','--cve',$Cve,'--modes','rag_atomic_mcp',
    '--model','gpt-5.6-luna','--max-iteration','5','--output-dir','/app/output/results')
& docker @dockerArgs
if($LASTEXITCODE -ne 0){throw 'Experiment ended with a failure; inspect its logs and summary.'}
