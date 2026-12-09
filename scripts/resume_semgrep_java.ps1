param(
    [string]$Batch='output/semgrep-java-20261129-221126-39ccc22c',
    [string]$Only='',
    [switch]$ListOnly
)
$ErrorActionPreference='Stop'
$project=Split-Path -Parent $PSScriptRoot
$batchPath=if([IO.Path]::IsPathRooted($Batch)){[IO.Path]::GetFullPath($Batch)}else{[IO.Path]::GetFullPath((Join-Path $project $Batch))}
$manifest=Get-Content (Join-Path $batchPath 'experiment.json') -Raw|ConvertFrom-Json
$summaryPath=Join-Path $batchPath 'launch_summary.json'
$done=@(Get-Content $summaryPath -Raw|ConvertFrom-Json)
$allJobs=@(foreach($rule in $manifest.rules){foreach($mode in $manifest.modes){
    [pscustomobject]@{rule_id=$rule;mode=$mode}
}})
function Get-RunStatuses([string]$rule,[string]$mode){
    $modePath=Join-Path $batchPath ($rule+'/'+$mode)
    if(!(Test-Path -LiteralPath $modePath)){return @()}
    return @(Get-ChildItem -LiteralPath $modePath -Recurse -Filter run_status.json -File -ErrorAction SilentlyContinue)
}
# Reconcile completed resume directories that may not have reached launch_summary.json.
foreach($job in $allJobs){
    if(@($done|Where-Object {$_.rule_id -eq $job.rule_id -and $_.mode -eq $job.mode}).Count){continue}
    $statuses=@(Get-RunStatuses $job.rule_id $job.mode)
    if($statuses.Count){
        $done += [pscustomobject]@{rule_id=$job.rule_id;mode=$job.mode;exit_code=$null;output=(Split-Path -Parent $statuses[-1].FullName);reconciled=$true}
    }
}
if($Only.Trim()){
    $requested=@($Only.Split(',',[System.StringSplitOptions]::RemoveEmptyEntries)|ForEach-Object {
        $parts=$_.Trim().Split('=')
        if($parts.Count -ne 2){throw "Invalid -Only item: $_. Use rule_id=mode."}
        [pscustomobject]@{rule_id=$parts[0];mode=$parts[1]}
    })
    foreach($job in $requested){
        if($job.rule_id -notin $manifest.rules){throw "Unknown rule: $($job.rule_id)"}
        if($job.mode -notin $manifest.modes){throw "Unknown mode: $($job.mode)"}
    }
    $candidateJobs=$requested
}else{
    $candidateJobs=$allJobs
}
$pending=@($candidateJobs|Where-Object {
    $candidate=$_
    !@($done|Where-Object {$_.rule_id -eq $candidate.rule_id -and $_.mode -eq $candidate.mode}).Count
})
$pending|Format-Table -AutoSize
Write-Host ('Remaining tasks: '+$pending.Count)
if($ListOnly -or !$pending.Count){return}
$provider=Join-Path $batchPath 'provider-config/config.toml'
$knowledge=Join-Path $batchPath 'knowledge_snapshot'
if(!(Test-Path $provider) -or !(Test-Path (Join-Path $knowledge 'chroma.sqlite3'))){throw 'Original provider or knowledge snapshot missing.'}
$apiLine=Select-String -LiteralPath $provider -Pattern '^env_key\s*=\s*"([A-Z_]+)"'|Select-Object -First 1
if(!$apiLine){throw 'Cannot identify credential environment variable from frozen provider config.'}
$apiName=$apiLine.Matches[0].Groups[1].Value
if(![Environment]::GetEnvironmentVariable($apiName,'Process')){throw "Set $apiName in this terminal; never paste the key into chat."}
& docker image inspect $manifest.image --format '{{.Id}}' | Out-Null
if($LASTEXITCODE -ne 0){throw 'Experiment image is unavailable.'}
$tag=(Get-Date -Format 'yyyyMMdd-HHmmss')+'-'+[guid]::NewGuid().ToString('N').Substring(0,6)
$resumeRoot=Join-Path $batchPath ('resume_records/'+$tag)
New-Item -ItemType Directory -Path $resumeRoot|Out-Null
$code=Join-Path $resumeRoot 'code'
New-Item -ItemType Directory -Path $code|Out-Null
Copy-Item -LiteralPath (Join-Path $project 'scripts') -Destination (Join-Path $code 'scripts') -Recurse
Copy-Item -LiteralPath (Join-Path $project 'src') -Destination (Join-Path $code 'src') -Recurse
$hashes=@(Get-ChildItem $code -Recurse -File|Where-Object {$_.Extension -in @('.py','.ps1')}|ForEach-Object {
    [pscustomobject]@{path=$_.FullName.Substring($code.Length);sha256=(Get-FileHash $_.FullName -Algorithm SHA256).Hash}
})
$hashes|ConvertTo-Json -Depth 4|Set-Content (Join-Path $resumeRoot 'code_hashes.json') -Encoding utf8
$imageId=& docker image inspect $manifest.image --format '{{.Id}}'
[ordered]@{original_batch=$batchPath;model=$manifest.model;iterations=$manifest.iterations;pending=$pending;image_id=$imageId;knowledge=$knowledge;note='Interrupted task restarted, not checkpoint-resumed. Current source snapshot recorded; original source snapshot was not available.'}|ConvertTo-Json -Depth 5|Set-Content (Join-Path $resumeRoot 'resume.json') -Encoding utf8
$mounts=@('-v',($code+'/scripts:/app/scripts:ro'),'-v',($code+'/src:/app/src:ro'))
& docker run --rm --security-opt seccomp=unconfined @mounts -v ($provider+':/provider-input.toml:ro') $manifest.image python scripts/check_semgrep_java_provider.py --input-config /provider-input.toml --api-env $apiName
if($LASTEXITCODE -ne 0){throw 'Offline provider/sandbox preflight failed.'}
foreach($job in $pending){
    # Do not overwrite partial outputs from the interrupted attempt.
    $out=Join-Path $batchPath ($job.rule_id+'/'+$job.mode+'/resume_'+$tag)
    New-Item -ItemType Directory -Path $out|Out-Null
    $task=Join-Path $manifest.prepared $job.rule_id
    if(!(Test-Path (Join-Path $task 'task.json'))){throw 'Prepared task missing.'}
    $name='semgrep-resume-'+$tag+'-'+($job.mode -replace 'rag_atomic','atomic')
    $argsDocker=@('run','--rm','--name',$name,'--security-opt','seccomp=unconfined')+$mounts+@(
        '-v',($task+':/app/datasets:ro'),'-v',($out+':/app/output'),
        '-v',($knowledge+':/kb-seed:ro'),'-v',($provider+':/home/appuser/.codex/config.toml:ro'),
        '-e','MY_API_KEY','-e','OPENAI_API_KEY','-e','CODEX_MODEL_PROVIDER=experiment_key',
        '-e','CODEX_HOME=/home/appuser/.codex','-e','EXPERIMENT_OUTPUT_ROOT=/app/output',
        '-e','CHROMA_HOST=','-e','CODEQL_METAOP_COLLECTION=codeql_java_metaops',
        $manifest.image,'python','scripts/run_semgrep_java_isolated.py',
        '--task','/app/datasets/task.json','--output-dir','/app/output','--agent','codex',
        '--model',$manifest.model,'--ablation-mode',$job.mode,'--max-iteration',[string]$manifest.iterations,
        '--no-cache-phase-output','--use-codeql-compile-mcp')
    Write-Host ('Running '+$job.rule_id+' / '+$job.mode+'; container='+$name)
    & docker @argsDocker
    $exitCode=$LASTEXITCODE
    $statuses=@(Get-ChildItem -LiteralPath $out -Recurse -Filter run_status.json -File)
    if(!$statuses.Count){throw "No run_status.json; inspect $out. Task was not marked completed."}
    $done += [pscustomobject]@{rule_id=$job.rule_id;mode=$job.mode;exit_code=$exitCode;output=$out;resumed=$true}
    $done|ConvertTo-Json -Depth 5|Set-Content $summaryPath -Encoding utf8
}
Write-Host ('Batch now has '+$done.Count+' recorded tasks.')
