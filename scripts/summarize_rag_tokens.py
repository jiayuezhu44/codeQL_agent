import json
from pathlib import Path

project_root = Path(__file__).resolve().parents[1]
root = project_root / 'output' / 'history'
output_dir = project_root / 'outputs' / 'rag_audit_20261102'
batches = sorted(root.glob('rag_*_1-10_*'))
if not batches:
    raise SystemExit(f'No matching RAG experiment batches in {root}')
output_dir.mkdir(parents=True, exist_ok=True)
groups=[]
details=[]
for d in batches:
    entries=json.loads((d/'summary.json').read_text(encoding='utf-8'))
    group={'mode':entries[0]['mode'],'examples':len(entries),'input':0,'output':0,'cached_input':0,'phases':0}
    for e in entries:
        row={'mode':e['mode'],'rule':e['rule_id'],'input':0,'output':0,'cached_input':0,'phases':0}
        results=list((d/e['rule_id']/e['mode']).glob('*/results'))
        assert len(results)==1,(e,results)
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
