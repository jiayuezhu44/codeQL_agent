"""Audit exported experiment token usage and MCP failures without model calls."""
import argparse
import json
import re
from pathlib import Path
from collections import Counter, defaultdict


def audit_tokens(batches, output_dir):
    groups=[]
    details=[]
    for d in batches:
        entries=json.loads((d/'summary.json').read_text(encoding='utf-8-sig'))
        if not entries:
            continue
        all_entries = entries
        for mode in dict.fromkeys(e['mode'] for e in all_entries):
            entries = [e for e in all_entries if e['mode'] == mode]
            group={'mode':entries[0]['mode'],'examples':len(entries),'input':0,'output':0,'cached_input':0,'phases':0}
            for e in entries:
                row={'mode':e['mode'],'rule':e['rule_id'],'input':0,'output':0,'cached_input':0,'phases':0}
                base = d/e['rule_id']/e['mode'] if (d/e['rule_id']/e['mode']).is_dir() else d/e['mode']
                results=list(base.glob('*/results'))
                if not results:
                    row['missing_results'] = True
                    details.append(row)
                    continue
                if len(results) != 1:
                    raise ValueError(f'Ambiguous results for {e}: {results}')
                for p in results[0].glob('*_metrics.json'):
                    m=json.loads(p.read_text(encoding='utf-8')); u=m.get('api_usage',{})
                    row['input']+=u.get('total_input_tokens',0)
                    row['output']+=u.get('total_output_tokens',0)
                    row['phases']+=1
                for p in results[0].glob('*_output.txt'):
                    for line in p.read_text(encoding='utf-8',errors='replace').splitlines():
                        try: event=json.loads(line)
                        except ValueError: continue
                        if event.get('type')=='turn.completed':
                            row['cached_input']+=event.get('usage',{}).get('cached_input_tokens',0)
                row['total']=row['input']+row['output']
                details.append(row)
                for k in ('input','output','cached_input','phases'): group[k]+=row[k]
            group['total']=group['input']+group['output']
            group['average']=group['total']/group['examples']
            groups.append(group)
    total={k:sum(g[k] for g in groups) for k in ('examples','input','output','cached_input','phases','total')}
    (output_dir / 'rag_token_summary.json').write_text(json.dumps({'groups':groups,'total':total,'examples':details},ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'groups':groups,'total':total},indent=2))


def audit_infra(batches, output_dir):
    rows = []
    for d in batches:
        counts=Counter(); affected=defaultdict(set); examples={}
        for p in d.rglob('*output.txt'):
            relative = p.relative_to(d).parts
            entries = json.loads((d/'summary.json').read_text(encoding='utf-8-sig'))
            matches = [e['rule_id'] for e in entries if relative[0] == e['mode']]
            rule = matches[0] if len(set(matches)) == 1 else relative[0]
            for line in p.read_text(encoding='utf-8',errors='replace').splitlines():
                try: e=json.loads(line)
                except ValueError: continue
                if e.get('type') in ('error','turn.failed'):
                    counts['cli_errors']+=1; affected['cli_errors'].add(rule)
                    examples.setdefault('cli_errors',[]).append({'rule':rule,'phase':p.name,'event':e})
                i=e.get('item',{})
                if e.get('type')!='item.completed' or i.get('type')!='mcp_tool_call': continue
                server=i.get('server',''); tool=i.get('tool','')
                counts[server+'_calls']+=1
                result=i.get('result') or {}
                txt=' '.join(c.get('text','') for c in result.get('content',[]) if isinstance(c,dict))
                if i.get('error') or re.search(r'error|not found|does not exist|timeout|timed out|failed|unavailable',txt,re.I):
                    key=server+'_errors'; counts[key]+=1; affected[key].add(rule)
                    if re.search(r'timeout|timed out', txt, re.I): counts[server+'_timeouts']+=1
                    if 'does not exists' in txt: counts[server+'_missing_collection']+=1
                    examples.setdefault(key,[])
                    sample={'tool':tool,'text':txt[:650],'error':i.get('error'),'rule':rule}
                    if len(examples[key])<4: examples[key].append(sample)
        rows.append({'group':d.name,'counts':dict(counts),'affected':{k:sorted(v) for k,v in affected.items()},'examples':examples})
    (output_dir / 'rag_infra_audit.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
    for r in rows:
        print(json.dumps(r,ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batches", type=Path, nargs="+", required=True, help="Directories containing summary.json")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--kind", choices=("all", "tokens", "infra"), default="all")
    args = parser.parse_args()
    batches = list(dict.fromkeys(p.resolve() for p in args.batches))
    for batch in batches:
        if not (batch / "summary.json").is_file():
            parser.error(f"Missing summary.json: {batch}")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    if args.kind in ("all", "tokens"):
        audit_tokens(batches, args.output_dir)
    if args.kind in ("all", "infra"):
        audit_infra(batches, args.output_dir)


if __name__ == "__main__":
    main()
