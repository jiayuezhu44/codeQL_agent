param(
    [Parameter(Mandatory)][ValidateSet('java20-metaop','java20-no-metaop','python-quality','semgrep29-whole')]
    [string]$Group,
    [switch]$Smoke,
    [switch]$ReverseRows,
    [ValidateRange(0, 2147483647)][int]$MaxIterations = 0,
    [switch]$RetryStringConcat,
    [switch]$CheckOnly
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$java = $Group -like 'java20-*'
$whole = $Group -eq 'semgrep29-whole'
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
if ($whole) {
    $mode = 'rag_whole_no_metaop_mcp'
    if ($records.Count -ne 30 -or $RetryStringConcat) {throw 'Expected the original Semgrep 30-row fixture set'}
}
$rows = @(for ($i=0; $i -lt $records.Count; $i++) {
    $item = $records[$i]
    if (!$java -and ($i -eq 4 -or (!$whole -and $item.category -notin 'best-practice','correctness'))) {continue}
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
if ($ReverseRows) { [array]::Reverse($rows) }
if ($Smoke) {
    $rows = @($rows[0])
    $records = @($records[$rows[0]-1])
    $iterations = '1'
    Write-Host "Smoke test: $($records[0].rule_id)"
}
$out = '/app/output/' + $Group + '-' + (Get-Date -Format yyyyMMdd-HHmmss-fff) + '/files/layered'
$pilot = @('app','python','-u','scripts/run_pilot_experiments.py','--preset',$preset,
    '--agent','pi','--csv',$csv,'--prepared-dir',$prepared,'--rows') + $rows + @(
    '--modes',$mode,'--model','gpt-5.6-luna','--max-iteration',$iterations,'--workers','1',
    '--stream-logs','--output-dir',$out)
Write-Host "$Group | $mode | files layered full | $($rows.Count) tasks | $out"
if ($CheckOnly) {Write-Output ($pilot -join ' '); return}
$compose = @('compose','--project-directory',$root,'-p','codeql_pi','-f',"$root/docker-compose.pi.yml")
$opts = @('run','--rm','-T','--no-deps','-e','PI_API_KEY','-e','PI_TOOL_MODE=files',
    '-e','PI_COMPACTION_MODE=layered','-e','PI_CATALOG_MODE=full','-e','PI_MAX_TURNS=120',
    '-e','PI_TIMEOUT_SECONDS=7200','-e','PI_RUN_TIMEOUT_SECONDS=604800',
    '-v',"$root/datasets:/app/datasets:ro",'-v',"$root/scripts:/app/scripts:ro",'-v',"$root/src:/app/src:ro")
# CodeQL writes IMB locks inside the selected prepared databases.
if ($java) {
    $compose = @('compose','--project-directory',$root,'-p','codeql_pi_java','-f',"$root/docker-compose.pi.yml",'-f',"$root/docker-compose.pi-java.yml")
    $copy = Join-Path $root ('output/pi/' + $out.Split('/')[3] + '/prepared')
    foreach ($item in $records) {
        $id = $item.rule_id
        if ($id -notmatch '^[a-zA-Z0-9_-]+$') {throw 'Invalid Java rule ID'}
        robocopy "$root/$prepared/$id" "$copy/$id" /E /XJ /R:1 /W:1 /XF .lock /NFL /NDL /NJH /NJS
        if ($LASTEXITCODE -ge 8) {throw "Database copy failed for $id"}
    }
    $opts += @('-e','PI_CHECK_JAVA_AST=1','-e','CHROMA_HOST=chroma','-v',"${copy}:/app/${prepared}:rw",
        '-e','CODEQL_METAOP_COLLECTION=codeql_java_metaops','-e','CODEQL_CATALOG_COLLECTION=codeql_java_ql_catalog',
        '-v',"$root/runtime/chroma-cache:/home/appuser/.cache/chroma")
} else {
    $opts += @('-v',"$root/${prepared}:/app/${prepared}:rw")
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
