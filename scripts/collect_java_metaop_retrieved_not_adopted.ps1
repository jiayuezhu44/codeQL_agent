param([string]$Audit="output/semgrep-java-metaop-causality-audit-20261201/audit.json",[string]$Out="output/java-metaop-retrieved-not-adopted-15-20261202")
$ErrorActionPreference="Stop";$root=(Resolve-Path .).Path
$rows=@((Get-Content $Audit -Raw -Encoding UTF8|ConvertFrom-Json)|Where-Object {$_.retrieved_ids.Count -gt 0 -and $_.adopted_ids.Count -eq 0})
if($rows.Count -ne 15){throw "Expected 15 rows; got $($rows.Count)"}
New-Item -ItemType Directory -Force $Out|Out-Null;$outPath=(Resolve-Path $Out).Path
function Long($p){if($p -and $p -notmatch '^\\\\\?\\'){return '\\?\'+[IO.Path]::GetFullPath($p)};return $p}
function Copy-Evidence($src,$dst){
 if(-not $src -or -not(Test-Path -LiteralPath (Long $src))){return};$ext=@('.txt','.json','.jsonl','.log','.csv','.ql','.yml','.yaml','.md','.sarif');$base=[IO.Path]::GetFullPath($src);$long=Long $src
 Get-ChildItem -LiteralPath $long -Recurse -File -ErrorAction SilentlyContinue|Where-Object {$ext -contains $_.Extension.ToLower()}|ForEach-Object {$plain=$_.FullName -replace '^\\\\\?\\','';$rel=$plain.Substring($base.Length).TrimStart('\','/');$to=Join-Path $dst $rel;New-Item -ItemType Directory -Force (Long (Split-Path $to -Parent))|Out-Null;Copy-Item -LiteralPath $_.FullName (Long $to) -Force}
}
function Find-Yaml($rule){
 $m=@(Get-ChildItem datasets/semgrep_rules_source_20261129/java -Recurse -File -Include *.yaml,*.yml|Where-Object {Select-String -LiteralPath $_.FullName -Pattern "^\s*-?\s*id:\s*$([regex]::Escape($rule))\s*$" -Quiet})
 if($rule -eq 'tainted-sql-string'){$s=@($m|Where-Object FullName -Match '[\\/]spring[\\/]');if($s.Count -eq 1){return $s}};return $m
}
function Find-Run($r){
 $c=@($r.run);foreach($p in @($r.evaluation_path,$r.query_path,$r.final_plan_path)){if($p){$c+=Split-Path (Split-Path $p -Parent) -Parent}};$c=@($c|Where-Object {$_ -and (Test-Path -LiteralPath (Long $_))}|Select-Object -Unique);$x=@($c|Where-Object {Test-Path -LiteralPath (Long (Join-Path $_ results))});if($x){return $x[0]};if($c){return $c[0]};return $null
}
$index=@();$n=0
foreach($r in $rows){
 $n++;$name='{0:D2}-{1}' -f $n,$r.rule;$dir=Join-Path $outPath $name;New-Item -ItemType Directory -Force $dir|Out-Null
 $yamls=@(Find-Yaml $r.rule);New-Item -ItemType Directory -Force (Join-Path $dir rule)|Out-Null;$yamls|ForEach-Object {Copy-Item -LiteralPath $_.FullName (Join-Path $dir "rule/$($_.Name)") -Force}
 $run=Find-Run $r;Copy-Evidence $run (Join-Path $dir run);$missing=@()
 foreach($id in $r.retrieved_ids){$short=if($id -match '^java_metaop_\d{3}$'){$id}else{"legacy-"+$id.Substring(7,12)};$md=Join-Path $dir "metaops/$short";New-Item -ItemType Directory -Force $md|Out-Null;if($id -match '^java_metaop_\d{3}$'){Copy-Evidence (Join-Path $root "knowledge_base/java_metaops/$id") (Join-Path $md definition);$impl=Join-Path $root "knowledge_base/java_metaops/implementations/$id.txt";if(Test-Path $impl){Copy-Item $impl (Join-Path $md "$id-implementation.txt") -Force}}else{$old=Join-Path $root "knowledge_base/catalog_java/metaop_raw/codeql_java_metaops/$id.json";if(Test-Path $old){Copy-Item $old (Join-Path $md definition.json) -Force}else{$missing+=$id}}}
 $key=@();$runCopy=Join-Path $dir run
 if(Test-Path $runCopy){$key=@(Get-ChildItem $runCopy -Recurse -File|Where-Object {$_.Name -match 'phase2|phase3|plan_iter|feedback_iter|iterative_metadata|analysis_plan|run_status'}|ForEach-Object {$_.FullName.Substring($dir.Length+1).Replace('\','/')})}
 $readme=@("# $($r.rule)","","- Classification: retrieved MetaOps, adopted none","- Analysis type: $($r.analysis_type)","- Final success: $($r.success)","- Final error: $($r.error)","- Retrieval calls: $($r.retrieval_calls)","- Retrieved IDs: $($r.retrieved_ids -join ', ')","- Analysis IDs: $($r.analysis_ids -join ', ')","- Adopted IDs: none","- Original run: $($r.run)","- Copied run source: $run","- Rule YAML: $(@($yamls|ForEach-Object FullName) -join '; ')","","## Reading order","","1. rule/ - original Semgrep YAML and examples.","2. run/results/phase2_* - retrieval and capability selection.","3. run/results/phase3_*, plan_iter_*, feedback_iter_* - subsequent actions.","4. generated query iterations and evaluation JSON files.","5. metaops/ - every returned MetaOp definition and fixture.","","## Key evidence files","")
 $readme+=@($key|ForEach-Object {"- $_"});if($missing){$readme+="","## Missing definitions","","No local definition: $($missing -join ', ')."}
 Set-Content (Join-Path $dir README.md) $readme -Encoding UTF8
 $index+=[pscustomobject]@{number=$n;rule=$r.rule;analysis_type=$r.analysis_type;success=$r.success;retrieval_calls=$r.retrieval_calls;retrieved_count=$r.retrieved_ids.Count;retrieved_ids=$r.retrieved_ids -join ';';adopted_ids='';yaml_count=$yamls.Count;run_source=$run;case_directory=$name}
}
$index|Export-Csv (Join-Path $outPath index.csv) -NoTypeInformation -Encoding UTF8
$index|ConvertTo-Json -Depth 5|Set-Content (Join-Path $outPath index.json) -Encoding UTF8
Copy-Item $Audit (Join-Path $outPath source-audit.json) -Force
Copy-Item output/semgrep-java-metaop-causality-audit-20261201/audit.csv (Join-Path $outPath source-audit.csv) -Force
Copy-Item output/semgrep-java-metaop-causality-audit-20261201/summary.json (Join-Path $outPath source-summary.json) -Force
$top=@("# Java MetaOp: retrieved but not adopted (15 rules)","","Source: output/semgrep-java-metaop-causality-audit-20261201/audit.json.","Filter: retrieved_ids is non-empty and adopted_ids is empty.","This is 24 returned minus 9 adopted = 15 rules.","","CodeQL databases and BQRS files are not duplicated. Original paths remain in each README and index.csv.","","## Rules","")
$top+=@($index|ForEach-Object {"- $($_.number.ToString('00')) $($_.rule): $($_.retrieved_count) returned, 0 adopted, success=$($_.success); $($_.case_directory)/README.md"})
Set-Content (Join-Path $outPath README.md) $top -Encoding UTF8
Write-Output "Created $outPath with $($rows.Count) rule directories."
