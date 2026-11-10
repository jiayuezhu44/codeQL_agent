"""Read only the latest exported experiment batch; preserve source artifacts."""
import json, re, os
from pathlib import Path
from collections import Counter
from datetime import datetime
from zoneinfo import ZoneInfo

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'outputs'/'latest_batch_20261103'
OUT.mkdir(parents=True,exist_ok=True)
base=Path('\\\\?\\'+str(ROOT/'output')) if os.name=='nt' else ROOT/'output'
modes=['no_rag','no_rag_no_feedback','rag_atomic','rag_whole','rag_atomic_no_metaop','rag_whole_no_metaop','rag_atomic_mcp','rag_whole_mcp','rag_atomic_no_metaop_mcp','rag_whole_no_metaop_mcp']
cases=[]; rounds=[]; groups=[]
def load(p): return json.loads(p.read_text(encoding='utf-8-sig'))
organized={}
for bucket in ('nomcp','mcp'):
    index=base/bucket/'实验索引.json'
    if index.is_file():
        for snapshot in load(index)['snapshots']:
            if snapshot['primary']:
                assert snapshot['mode'] not in organized,snapshot['mode']
                organized[snapshot['mode']]=base/snapshot['destination']
for mode in modes:
    dirs=sorted(p for p in base.glob(mode+'_1-20_*') if re.fullmatch(re.escape(mode)+r'_1-20_\d{8}_\d{6}',p.name))
    if mode in organized and not dirs:
        d=organized[mode]
        selected={e['rule_id']:(e,d) for e in load(d/'summary.json')}
        assert len(selected)==20,(mode,len(selected))
    else:
        if not dirs or not (dirs[-1]/'summary.json').is_file():
            groups.append(dict(mode=mode,state='未导出/待完成',n=0,success=None));continue
        d=dirs[-1]
        # A later partial export can complete or replace earlier rule records.
        selected={e['rule_id']:(e,d) for e in load(d/'summary.json')}
        continuations=sorted(p for p in base.iterdir() if p.is_dir() and
            re.fullmatch(re.escape(mode)+r'_\d+-\d+_\d{8}_\d{6}',p.name) and
            p.name.rsplit('_',2)[-2:]>=d.name.rsplit('_',2)[-2:] and
            not p.name.startswith(mode+'_1-20_') and (p/'summary.json').is_file())
        for part in continuations:
            for e in load(part/'summary.json'): selected[e['rule_id']]=(e,part)
    entries=list(selected.values())
    assert len(entries)<=20,(mode,len(entries))
    g=dict(mode=mode,directory=d.name,directories=sorted({p.name for _,p in entries}),models={},state='已导出' if len(entries)==20 else f'部分完成 {len(entries)}/20',n=len(entries),success=0,rounds=0,compiled=0,executed=0,input=0,output=0,seconds=0,chroma=0,chroma_failed=0,lsp=0,lsp_timeout=0,network=0)
    for e,d in entries:
        status=e.get('status',{});rule=e['rule_id']
        results=list((d/rule/mode).glob('*/results'))
        assert len(results)==1,(mode,rule,results)
        r=results[0]; mp=r/'iterative_metadata.json'
        meta=load(mp).get('analysis_metadata',{}) if mp.exists() else {}
        its=meta.get('iterations',[])
        model_match=re.search(r'_5-iterations_(.+?)_'+re.escape(mode)+r'$',r.parent.name)
        model=model_match[1] if model_match else 'unknown'
        g['models'][model]=g['models'].get(model,0)+1
        c=dict(mode=mode,rule=rule,model=model,batch=d.name,success=int(bool(status.get('success'))),rounds=status.get('total_iterations',0),compiled=0,executed=0,input=0,output=0,cached=0,seconds=meta.get('duration_seconds'),chroma=0,chroma_failed=0,lsp=0,lsp_timeout=0,network=0,error=status.get('error') or '',source=str(r).removeprefix('\\\\?\\'),tp=None,fp=None,fn=None,tn=None)
        for p in r.glob('*_metrics.json'):
            u=load(p).get('api_usage',{});c['input']+=u.get('total_input_tokens',0);c['output']+=u.get('total_output_tokens',0)
        for p in r.glob('*_output.txt'):
            for line in p.read_text(encoding='utf-8',errors='replace').splitlines():
                try:ev=json.loads(line)
                except ValueError:continue
                if ev.get('type')=='turn.completed':c['cached']+=ev.get('usage',{}).get('cached_input_tokens',0)
                if ev.get('type')=='error':c['network']+=1
                item=ev.get('item',{})
                if ev.get('type')!='item.completed' or item.get('type')!='mcp_tool_call':continue
                txt=json.dumps(item.get('result') or {},ensure_ascii=False)
                if item.get('server')=='chroma':
                    c['chroma']+=1
                    if item.get('error') or item.get('status')=='failed' or re.search(r'Error executing tool',txt,re.I):c['chroma_failed']+=1
                if item.get('server')=='codeql':
                    c['lsp']+=1
                    if re.search(r'timeout|timed out',txt,re.I):c['lsp_timeout']+=1
        for it in its:
            n=it['iteration'];ep=r/f'evaluation_iter_{n}.json';v=load(ep) if ep.exists() else {}
            # Evaluation files can contain a wrapper in other workflow versions.
            for key in ('evaluation','vuln_eval_result'):
                if key in v and isinstance(v[key],dict):v=v[key]
            compiled=int(bool(it.get('compilation_successful')));executed=int(bool(it.get('success')))
            c['compiled']+=compiled;c['executed']+=executed
            u=load(r/f'phase3_iter_{n}_metrics.json').get('api_usage',{}) if (r/f'phase3_iter_{n}_metrics.json').exists() else {}
            row=dict(mode=mode,rule=rule,iteration=n,compiled=compiled,executed=executed,input=u.get('total_input_tokens',0),output=u.get('total_output_tokens',0),tp=v.get('tp'),fp=v.get('fp'),fn=v.get('fn'),tn=v.get('tn'),error=it.get('error') or '',source=str(r/f'compilation_iter_{n}.txt').removeprefix('\\\\?\\'))
            rounds.append(row)
            if n==c['rounds']:
                for k in ('tp','fp','fn','tn'):c[k]=v.get(k)
        log=(d/rule/(mode+'.log')).read_text(encoding='utf-8',errors='replace')
        if c['seconds'] is None:
            stamps=re.findall(r'^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d{3}) -',log,re.M)
            if stamps:c['seconds']=(datetime.strptime(stamps[-1],'%Y-%m-%d %H:%M:%S,%f')-datetime.strptime(stamps[0],'%Y-%m-%d %H:%M:%S,%f')).total_seconds()
        c['failure']='成功' if c['success'] else ('前置/流程失败' if not c['rounds'] else ('末轮编译失败' if not its or not its[-1].get('compilation_successful') else ('末轮执行失败' if not its[-1].get('success') else '检测结果未达标')))
        c['total']=c['input']+c['output'];cases.append(c)
        for k in ('success','rounds','compiled','executed','input','output','chroma','chroma_failed','lsp','lsp_timeout','network'):g[k]+=c[k]
        g['seconds']+=c['seconds'] or 0
    g['total']=g['input']+g['output'];groups.append(g)
assert len({(c['mode'],c['rule']) for c in cases})==len(cases)
data=dict(snapshot=datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(),groups=groups,cases=cases,rounds=rounds)
(OUT/'analysis_data.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(groups,ensure_ascii=False,indent=2))
print('Evaluation example:',next((x for x in rounds if x['tp'] is not None),None))
