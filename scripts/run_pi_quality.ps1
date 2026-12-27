param(
    [Parameter(Mandatory)][ValidateSet('java20-metaop','java20-no-metaop','python-quality','semgrep29-whole','semgrep29-atomic-metaop','semgrep29-atomic-no-metaop')]
    [string]$Group,
    [ValidateSet('inherit','native','batch','fallback-native','fallback-batch','auto-batch')][string]$Phase2Strategy = 'inherit',
    [ValidateRange(1000,195839)][int]$Phase2InputTokens = 70000,
    [ValidateRange(1,1000)][int]$BatchCases = 20,
    [ValidateRange(1000,150000)][int]$BatchTokens = 50000,
    [string]$Model = 'gpt-5.6-luna',
    [switch]$Smoke,
    [switch]$Phase2FailuresOnly,
    [switch]$Phase3FailuresOnly,
    [switch]$ReverseRows,
    [ValidateRange(0, 2147483647)][int]$MaxIterations = 0,
    [switch]$RetryStringConcat,
    [switch]$CheckOnly,
    [ValidateSet('full','compact')][string]$CatalogMode
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$java = $Group -like 'java20-*'
if (!$CatalogMode) { $CatalogMode = if ($java) {'compact'} else {'full'} }
if (!$java -and $Phase2Strategy -in 'batch','fallback-batch','auto-batch') {throw 'Batch requires AutoChecker Java cases'}
Write-Host "Phase 2: $Phase2Strategy | batch caps: $BatchCases cases, $BatchTokens estimated tokens"
$whole = $Group -eq 'semgrep29-whole'
$semgrep = $Group -like 'semgrep29-*'
$mode = if ($Group -eq 'java20-metaop') {'rag_atomic_mcp'} else {'rag_atomic_no_metaop_mcp'}
if ($java) {
    $preset = 'java'
    $csv = 'datasets/autochecker_selected_20_rules.csv'
    $prepared = 'datasets/autochecker_pmd_java/prepared'
    if (!(Test-Path "$root/knowledge_base/chroma_db_java/chroma.sqlite3")) {throw 'Missing Java knowledge base'}
} else {
    $preset = 'python'
    $csv = 'datasets/ha_selected_30.csv'
    $prepared = 'datasets/ha_selected_30/prepared'
}
$records = @(Import-Csv "$root/$csv" -Encoding UTF8)
if ($semgrep) {
    $mode = switch ($Group) {
        'semgrep29-whole' {'rag_whole_mcp'}
        'semgrep29-atomic-metaop' {'rag_atomic_mcp'}
        'semgrep29-atomic-no-metaop' {'rag_atomic_no_metaop_mcp'}
    }
    if ($records.Count -ne 30 -or $RetryStringConcat) {throw 'Expected the original Semgrep 30-row fixture set'}
}
$rows = @(for ($i=0; $i -lt $records.Count; $i++) {
    $item = $records[$i]
    if (!$java -and ($i -eq 4 -or (!$semgrep -and $item.category -notin 'best-practice','correctness'))) {continue}
    $task = Join-Path "$root/$prepared" ($item.rule_id + '/task.json')
    if (!(Test-Path -LiteralPath $task -PathType Leaf)) {throw "Missing $task"}
    $i+1
})
if (($java -and $rows.Count -ne 22) -or !$rows.Count) {throw 'Unexpected selection'}
# Java20 used 0 for unlimited runs. Cap legacy command lines as well.
if ($java -and ($MaxIterations -eq 0 -or $MaxIterations -gt 100)) {
    $MaxIterations = 100
}
$iterations = [string]$MaxIterations
if ($RetryStringConcat) {
    if ($java -or $Smoke) {throw 'RetryStringConcat requires python-quality without Smoke'}
    $rows = @($rows | Where-Object { $records[$_ - 1].rule_id -eq 'string-concat-in-list' })
    if ($rows.Count -ne 1) {throw 'Expected one string-concat-in-list task'}
}
if ($Phase3FailuresOnly) {
    if ($Phase2FailuresOnly -or $Smoke -or (!$java -and !$whole)) {throw 'Phase3FailuresOnly requires Java or Semgrep whole without other filters'}
    $targets = if ($whole) {@('regex_dos')} elseif ($Group -eq 'java20-metaop') {
        @('codestyle__UnnecessaryImport','errorprone__NullAssignment')
    } else {@('codestyle__UnnecessaryImport')}
    $rows = @($rows | Where-Object { $records[$_ - 1].rule_id -in $targets })
    if ($rows.Count -ne $targets.Count) {throw 'Incomplete Phase 3 selection'}
    Write-Host "Phase 3 context failure rerun: $targets"
}
if ($Phase2FailuresOnly) {
    if (!$java -or $Smoke) {throw 'Phase2FailuresOnly requires Java without Smoke'}
    $targets = @('errorprone__BrokenNullCheck','performance__UseStringBufferForStringAppends')
    if ($Group -eq 'java20-metaop') {
        $targets += @('errorprone__AssignmentToNonFinalStatic','performance__InefficientEmptyStringCheck')
    }
    $rows = @($rows | Where-Object { $records[$_ - 1].rule_id -in $targets })
    if ($rows.Count -ne $targets.Count) {throw 'Incomplete Phase 2 selection'}
    Write-Host "Planning only: $targets"
}
if ($ReverseRows) { [array]::Reverse($rows) }
if ($Smoke) {
    $rows = @($rows[0])
    $iterations = '1'
    Write-Host "Smoke test: $($records[$rows[0]-1].rule_id)"
}
$out = '/app/output/' + $Group + '-' + (Get-Date -Format yyyyMMdd-HHmmss-fff) + '/files/layered'
if ($Phase2FailuresOnly) { $out = $out.Replace('/app/output/',"/app/output/phase2-only-$Phase2Strategy-") }
if ($Phase3FailuresOnly) { $out = $out.Replace('/app/output/', '/app/output/phase3-rerun-') }
$pilot = @('app','python','-u','scripts/run_pilot_experiments.py','--preset',$preset,
    '--agent','pi','--csv',$csv,'--prepared-dir',$prepared,'--rows') + $rows + @(
    '--modes',$mode,'--model',$Model,'--max-iteration',$iterations,'--workers','1',
    '--stream-logs','--output-dir',$out)
Write-Host "$Group | $mode | files layered $CatalogMode | $($rows.Count) tasks | $out"
if ($CheckOnly) {Write-Output ($pilot -join ' '); return}
$modelDir = $env:PI_AGENT_DIR_HOST
if (!$modelDir) {
    $localModels = Join-Path $root '.runtime/pi-agent/models.json'
    if (Test-Path -LiteralPath $localModels -PathType Leaf) {
        $modelDir = Split-Path -Parent $localModels
    } else { $modelDir = Join-Path ([Environment]::GetFolderPath('UserProfile')) '.pi/agent' }
}
$modelFile = Join-Path $modelDir 'models.json'
if (!(Test-Path -LiteralPath $modelFile -PathType Leaf)) {throw "Missing model configuration file: $modelFile"}
$null = Get-Content -LiteralPath $modelFile -Raw | ConvertFrom-Json
$env:PI_AGENT_DIR_HOST = (Resolve-Path -LiteralPath $modelDir).Path
$compose = @('compose','--project-directory',$root,'-p','codeql_pi','-f',"$root/docker-compose.pi.yml")
$opts = @('run','--rm','-T','--no-deps','-e','PI_API_KEY','-e','PI_TOOL_MODE=files',
    '-e','PI_COMPACTION_MODE=layered','-e',"PI_CATALOG_MODE=$CatalogMode",'-e','PI_AST_CACHE_DIR=/app/output/ast-cache/java','-e','PI_MAX_TURNS=120',
    '-e',"PI_PHASE2_STRATEGY=$Phase2Strategy",'-e',"PI_BATCH_CASES=$BatchCases",'-e',"PI_BATCH_TOKENS=$BatchTokens",
    '-e',"PI_PHASE2_INPUT_TOKENS=$Phase2InputTokens",
    '-e','PI_TIMEOUT_SECONDS=7200','-e','PI_RUN_TIMEOUT_SECONDS=604800',
    '-v',"$root/datasets:/app/datasets:ro",'-v',"$root/scripts:/app/scripts:ro",'-v',"$root/src:/app/src:ro",
    '-v',"$root/tools/pi-agent/runner.ts:/app/tools/pi-agent/runner.ts:ro",
    '-v',"$root/tools/pi-agent/catalog-window.ts:/app/tools/pi-agent/catalog-window.ts:ro",
    '-v',"$root/tools/pi-agent/compaction.ts:/app/tools/pi-agent/compaction.ts:ro")
# CodeQL writes IMB locks inside the selected prepared databases.
if ($Phase2FailuresOnly) { $opts += @('-e','PI_PHASE2_ONLY=1') }
if ($java -or $semgrep) {
    $copy = Join-Path $root ('output/pi/' + $out.Split('/')[3] + '/prepared')
    foreach ($rowNumber in $rows) {
        $item = $records[$rowNumber-1]
        $id = $item.rule_id
        if ($id -notmatch '^[a-zA-Z0-9_-]+$') {throw 'Invalid rule ID'}
        robocopy "$root/$prepared/$id" "$copy/$id" /E /XJ /R:1 /W:1 /XF .lock /NFL /NDL /NJH /NJS
        if ($LASTEXITCODE -ge 8) {throw "Database copy failed for $id"}
    }
    $opts += @('-v',"${copy}:/app/${prepared}:rw")
} else {
    $opts += @('-v',"$root/${prepared}:/app/${prepared}:rw")
}
if ($java) {
    $compose = @('compose','--project-directory',$root,'-p','codeql_pi_java','-f',"$root/docker-compose.pi.yml",'-f',"$root/docker-compose.pi-java.yml")
    $opts += @('-e','PI_CHECK_JAVA_AST=1','-e','CHROMA_HOST=chroma',
        '-e','CODEQL_METAOP_COLLECTION=codeql_java_metaops','-e','CODEQL_CATALOG_COLLECTION=codeql_java_ql_catalog',
        '-v',"$root/runtime/chroma-cache:/home/appuser/.cache/chroma")
}
docker @compose up -d chroma
if ($LASTEXITCODE) {throw 'Chroma startup failed'}
$oldKey = $env:PI_API_KEY
try {
    if (!$oldKey) {
        $secret = Read-Host 'PI API Key' -AsSecureString
        $env:PI_API_KEY = [System.Net.NetworkCredential]::new('', $secret).Password
    }
    if (!$env:PI_API_KEY) {throw 'Missing PI API Key'}
    docker @compose @opts @pilot
    if ($LASTEXITCODE) {throw "Experiment exited with code $LASTEXITCODE"}
} finally { $env:PI_API_KEY = $oldKey }
