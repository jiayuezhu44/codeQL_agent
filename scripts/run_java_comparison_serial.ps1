param(
    [Parameter(Mandatory=$true)][ValidateSet('AutoChecker','QLCoder')][string]$Dataset,
    [Parameter(Mandatory=$true)][string]$KeyNoMetaop,
    [Parameter(Mandatory=$true)][string]$KeyMetaop
)
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
Set-Location $root
if([string]::IsNullOrWhiteSpace($KeyNoMetaop) -or [string]::IsNullOrWhiteSpace($KeyMetaop)){throw 'Empty API key'}
$stamp=(Get-Date -Format 'yyyyMMdd-HHmmss')+'-'+[guid]::NewGuid().ToString('N').Substring(0,6)
$batch=Join-Path $root ('output/'+$Dataset.ToLower()+'-serial-'+$stamp)
New-Item -ItemType Directory -Path $batch | Out-Null
$configHome=if($env:CODEX_CONFIG_HOME){$env:CODEX_CONFIG_HOME}else{Join-Path $env:USERPROFILE '.codex'}
$provider=Join-Path $batch 'provider-config'
py -3.11 scripts/prepare_semgrep_java_provider.py --input-config (Join-Path $configHome 'config.toml') --output-dir $provider --api-env MY_API_KEY
if($LASTEXITCODE -ne 0){throw 'Provider export failed'}
# The 13 valid paired-database CVEs used in the original PPT comparison.
$cves=@('CVE-2025-1584','CVE-2025-22223','CVE-2025-48734','CVE-2025-52520',
    'CVE-2025-53103','CVE-2025-53506','CVE-2025-48955','CVE-2025-49009',
    'CVE-2025-4641','CVE-2025-52888','CVE-2025-46558','CVE-2025-48988','CVE-2025-48976')
$source=[IO.Path]::GetFullPath((Join-Path $root '../other_file/article/QLCoder/qlcoder'))
if($Dataset -eq 'QLCoder'){
    foreach($cve in $cves){foreach($side in @('vul','fix')){
        if(!(Test-Path (Join-Path $source ('cves/'+$cve+'/'+$cve+'-'+$side+'/codeql-database.yml')))){
            throw "Missing completed database: $cve $side"
        }
    }}
}
$modes=@('rag_atomic_mcp','rag_atomic_no_metaop_mcp')
@{dataset=$Dataset;model='gpt-5.6-luna';iterations=5;modes=$modes;cves=$(if($Dataset -eq 'QLCoder'){$cves}else{@()})} |
    ConvertTo-Json -Depth 4 | Set-Content (Join-Path $batch 'experiment.json') -Encoding UTF8
$savedKey=$env:MY_API_KEY
$reports=@()
try {
    foreach($mode in $modes){
        $env:MY_API_KEY=if($mode -eq 'rag_atomic_mcp'){$KeyMetaop}else{$KeyNoMetaop}
        $name=$Dataset.ToLower()+'-'+$mode.Replace('_','-')+'-'+$stamp
        $out=Join-Path $batch $mode
        New-Item -ItemType Directory -Path $out | Out-Null
        $image=if($Dataset -eq 'QLCoder'){'codeql_agent-qlcoder:latest'}else{'codeql_agent-app:latest'}
        $dockerArgs=@('run','--name',$name,'--security-opt','seccomp=unconfined',
            '--network','container:codeql_qlcoder-chroma-1',
            '-e','MY_API_KEY','-e','CODEX_MODEL_PROVIDER=experiment_key',
            '-e','CODEX_HOME=/home/appuser/.codex',
            '-e','CHROMA_HOST=127.0.0.1','-e','CHROMA_PORT=8000','-e','CHROMA_AUTH_TOKEN=test',
            '-e','CODEQL_METAOP_COLLECTION=codeql_java_metaops','-e','PYTHONUNBUFFERED=1',
            '-e','EXPERIMENT_OUTPUT_ROOT=/app/output',
            '-v',($root+'/src:/app/src:ro'),'-v',($root+'/scripts:/app/scripts:ro'),
            '-v',($out+':/app/output'),'-v',($provider+'/config.toml:/home/appuser/.codex/config.toml:ro'),
            '-v',($root+'/runtime/chroma-cache:/home/appuser/.cache/chroma'))
        if($Dataset -eq 'AutoChecker'){
            $dockerArgs+=@('-v',($root+'/datasets:/app/datasets'),$image,'python','-u',
                'scripts/run_pilot_experiments.py','--preset','java','--all','--workers','1',
                '--csv','datasets/autochecker_selected_20_rules.csv','--stream-logs')
        }else{
            $dockerArgs+=@('-v',($source+':/qlcoder'),$image,'python','-u',
                'scripts/run_QLCoder_experiments.py','--qlcoder-root','/qlcoder','--cve')+$cves
        }
        $dockerArgs+=@('--modes',$mode,'--model','gpt-5.6-luna','--max-iteration','5','--output-dir','/app/output/results')
        Write-Host "Starting $Dataset / $mode. Results: $out"
        Write-Host "Follow logs: docker logs -f $name"
        & docker @dockerArgs
        $exitCode=$LASTEXITCODE
        if($exitCode -notin @(0,1)){throw "Container failed with exit code $exitCode; next group not started"}
        $summary=if($Dataset -eq 'QLCoder'){Join-Path $out 'results/summary_QLCoder.json'}else{Join-Path $out 'results/summary.json'}
        if(!(Test-Path $summary)){throw 'No batch summary: startup/infrastructure failed; next group not started'}
        $items=@(Get-Content $summary -Raw -Encoding UTF8 | ConvertFrom-Json)
        $expected=if($Dataset -eq 'QLCoder'){13}else{22}
        if($items.Count -ne $expected){throw "Batch incomplete ($($items.Count)/$expected); next group not started"}
        $reports+=@{mode=$mode;container=$name;exit_code=$exitCode;summary=$summary}
        $reports|ConvertTo-Json -Depth 4|Set-Content (Join-Path $batch 'launch_summary.json') -Encoding UTF8
        Write-Host "Finished $mode ($expected tasks); exit=$exitCode"
    }
    Write-Host "Both groups finished. Results: $batch"
} finally {
    $env:MY_API_KEY=$savedKey
}
