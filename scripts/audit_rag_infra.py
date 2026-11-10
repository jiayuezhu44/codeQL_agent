import json, re
from pathlib import Path
from collections import Counter, defaultdict

rows=[]
project_root = Path(__file__).resolve().parents[1]
root = project_root / 'output' / 'history'
output_dir = project_root / 'outputs' / 'rag_audit_20261102'
batches = sorted(root.glob('rag_*_1-10_*'))
if not batches:
    raise SystemExit(f'No matching RAG experiment batches in {root}')
output_dir.mkdir(parents=True, exist_ok=True)
for d in batches:
    counts=Counter(); affected=defaultdict(set); examples={}
    for p in d.rglob('*output.txt'):
        rule=p.relative_to(d).parts[0]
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
            if i.get('error') or re.search(r'error|not found|does not exist|timeout|failed|unavailable',txt,re.I):
                key=server+'_errors'; counts[key]+=1; affected[key].add(rule)
                if 'timeout' in txt.lower(): counts[server+'_timeouts']+=1
                if 'does not exists' in txt: counts[server+'_missing_collection']+=1
                examples.setdefault(key,[])
                sample={'tool':tool,'text':txt[:650],'error':i.get('error'),'rule':rule}
                if len(examples[key])<4: examples[key].append(sample)
    rows.append({'group':d.name,'counts':dict(counts),'affected':{k:sorted(v) for k,v in affected.items()},'examples':examples})
(output_dir / 'rag_infra_audit.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
for r in rows:
    print(json.dumps(r,ensure_ascii=False))
