"""Read historical JSONL tool events, without rerunning experiments."""
import collections
import json
import re
import os
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
if os.name == 'nt': ROOT = Path('//?/' + ROOT.as_posix())
OUT = ROOT / 'output/java20-metaop-audit-20261130'
BATCHES = {'metaop': 'java20-rag-atomic-mcp-gpt-56-luna-20261124154928',
           'no_metaop': 'java20-rag-atomic-no-metaop-mcp-gpt-56-luna-20261124154643'}
OUT.mkdir(exist_ok=True)
all_rows = []
calls = []
for group, batch in BATCHES.items():
    for rule in sorted((ROOT / 'output' / batch / 'results').iterdir()):
        if not rule.is_dir(): continue
        summary = json.loads((rule / 'summary.json').read_text(encoding='utf-8'))[0]
        run_name = Path(summary['status']['output_dir']).parent.name
        result_dirs = list(rule.glob('*/' + run_name + '/results'))
        if len(result_dirs) != 1: raise ValueError(str(rule))
        results = result_dirs[0]
        row = dict(group=group, rule=rule.name, success=summary['status']['success'],
                   result_dir=str(results.relative_to(ROOT)), files=0, parse_errors=0,
                   catalog_attempts=0, catalog_success=0, metaop_attempts=0, metaop_success=0,
                   selected_lines=[], missing=collections.Counter(), collections=collections.Counter())
        for f in sorted(results.glob('*_output.txt')):
            row['files'] += 1
            for line_number, line in enumerate(f.read_text(encoding='utf-8').splitlines(), 1):
                try: event = json.loads(line)
                except ValueError:
                    row['parse_errors'] += 1
                    continue
                if event.get('type') != 'item.completed': continue
                item = event.get('item', {})
                if item.get('type') == 'agent_message':
                    for text in item.get('text', '').splitlines():
                        if re.search(r'Matched MetaOp|Selected MetaOp|metaop:java_metaop|java_metaop_\d+', text, re.I):
                            row['selected_lines'].append(dict(file=f.name, line=line_number, text=text))
                if item.get('type') != 'mcp_tool_call': continue
                args = item.get('arguments') or {}
                if isinstance(args, str):
                    try: args=json.loads(args)
                    except ValueError: args={}
                col = args.get('collection_name', '')
                result = json.dumps(item.get('result'), ensure_ascii=False)
                missing = re.findall(r'Collection \[([^\]]+)\] does not exist', result)
                for m in set(missing): row['missing'][m] += 1
                if col: row['collections'][col] += 1
                ok = item.get('status') == 'completed' and not item.get('error') and not missing and 'Error executing tool' not in result
                if 'catalog' in col:
                    row['catalog_attempts'] += 1
                    row['catalog_success'] += int(ok)
                if col == 'codeql_java_metaops':
                    row['metaop_attempts'] += 1
                    row['metaop_success'] += int(ok)
                calls.append(dict(group=group, rule=rule.name, file=str(f.relative_to(ROOT)), line=line_number,
                                  tool=item.get('tool'), collection=col, ok=ok, missing=missing, arguments=args))
        queries = sorted(results.glob('*query-iter-*.ql'))
        final = results / Path(summary['status']['final_query']).name if summary['status'].get('final_query') else (queries[-1] if queries else None)
        row['final_query'] = str(final.relative_to(ROOT)) if final else None
        row['final_metaop_ids'] = sorted(set(re.findall(r'java_metaop_\d+', final.read_text(encoding='utf-8')))) if final else []
        all_rows.append(row)
(OUT/'usage.json').write_text(json.dumps(all_rows, ensure_ascii=False, indent=2), encoding='utf-8')
(OUT/'tool_calls.json').write_text(json.dumps(calls, ensure_ascii=False, indent=2), encoding='utf-8')
for group in BATCHES:
    rows=[r for r in all_rows if r['group']==group]
    print(group, 'rules',len(rows),'logs',sum(r['files'] for r in rows),'parse errors',sum(r['parse_errors'] for r in rows))
    for key in ['catalog_attempts','catalog_success','metaop_attempts','metaop_success']:
        print(key, sum(r[key] for r in rows), 'rules',sum(bool(r[key]) for r in rows))
    print('missing',dict(sum((r['missing'] for r in rows),collections.Counter())))
    print('collections',dict(sum((r['collections'] for r in rows),collections.Counter())))
    non_none=[(r['rule'],s) for r in rows for s in r['selected_lines'] if not re.search(r'Matched MetaOp: (?:None|none|N/A)',s['text'])]
    print('non-none mentions',json.dumps(non_none,ensure_ascii=False)[:9000])
