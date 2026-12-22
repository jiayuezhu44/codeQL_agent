$root = Join-Path $PSScriptRoot "../output/pi/semgrep29-whole-20261220-183458-473"
$rows = @(foreach ($dir in Get-ChildItem $root -Recurse -Directory -Filter results) {
    $meta = (Get-Content (Join-Path $dir.FullName iterative_metadata.json) -Raw | ConvertFrom-Json).analysis_metadata
    $iterations = @($meta.iterations | Where-Object {$_.iteration -le 5})
    $success = @($iterations | Where-Object {
        $ep = Join-Path $dir.FullName "evaluation_iter_$($_.iteration).json"
        if (!(Test-Path $ep)) {return $false}
        $e = (Get-Content $ep -Raw | ConvertFrom-Json).evaluation
        $null -ne $e -and $e.fp -eq 0 -and $e.fn -eq 0 -and $_.compilation_successful
    } | Sort-Object iteration | Select-Object -First 1)
    $n = if ($success.Count) {$success[0].iteration} else {5}
    $log = @(Get-Content (Get-ChildItem $dir.FullName -Filter "iterative_vuln_analysis*.log" | Select-Object -First 1).FullName)
    $start = [datetime]::ParseExact($log[0].Substring(0,23), "yyyy-MM-dd HH:mm:ss,fff", $null)
    $endLine = $log | Where-Object {$_ -match "Saved iteration $n feedback:"} | Select-Object -First 1
    if (!$endLine) {throw "Missing cutoff time for $($meta.rule_id) iteration $n"}
    $end = [datetime]::ParseExact($endLine.Substring(0,23), "yyyy-MM-dd HH:mm:ss,fff", $null)
    $tokens = 0L
    foreach ($file in Get-ChildItem $dir.FullName -Filter "*metrics.json") {
        if ($file.Name -ne "phase2_metrics.json" -and !($file.Name -match "^phase3_iter_(\d+)_metrics.json$" -and [int]$Matches[1] -le $n)) {continue}
        $u = (Get-Content $file.FullName -Raw | ConvertFrom-Json).api_usage
        $tokens += $u.total_input_tokens + $u.total_output_tokens + $u.total_cache_read_tokens + $u.total_cache_creation_tokens
    }
    $eval = (Get-Content (Join-Path $dir.FullName "evaluation_iter_$n.json") -Raw | ConvertFrom-Json).evaluation
    [pscustomobject]@{rule=$meta.rule_id; success=($success.Count -gt 0); rounds=$n; minutes=($end-$start).TotalMinutes; tokens=$tokens; correct=($eval.tp+$eval.tn); samples=($eval.tp+$eval.tn+$eval.fp+$eval.fn)}
})
function Get-Statistics($items,$field) {
    $values = @($items | ForEach-Object {$_.$field} | Sort-Object)
    $sum = ($values | Measure-Object -Sum).Sum
    $median = ($values[[int][math]::Floor(($values.Count-1)/2)] + $values[[int][math]::Floor($values.Count/2)])/2
    [pscustomobject]@{sum=$sum; mean=$sum/$values.Count; median=$median}
}
$ok = @($rows | Where-Object success)
[pscustomobject]@{tasks=$rows.Count; succeeded=$ok.Count; correct=($rows.correct|Measure-Object -Sum).Sum; samples=($rows.samples|Measure-Object -Sum).Sum; successRounds=(Get-Statistics $ok rounds); allRounds=(Get-Statistics $rows rounds); successTime=(Get-Statistics $ok minutes); allTime=(Get-Statistics $rows minutes); successTokens=(Get-Statistics $ok tokens); allTokens=(Get-Statistics $rows tokens); failed=@($rows|Where-Object {!$_.success}|Select-Object rule,correct,samples)} | ConvertTo-Json -Depth 5
