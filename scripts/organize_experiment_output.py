"""Plan and verify a lossless reorganization of exported experiment results."""
import argparse,csv,json,os,re,shutil,hashlib
from pathlib import Path
from collections import Counter
from datetime import datetime
from zoneinfo import ZoneInfo

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output'
BUILD=ROOT/'outputs/latest_batch_20261103/.build_organize_20261105'

def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def long(p):return Path('\\\\?\\'+str(p.resolve())) if os.name=='nt' else p.resolve()
def inside(p):
 p=p.resolve();assert p.is_relative_to(OUT.resolve()) and p!=OUT.resolve(),p
 return long(p)
def dump(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf8')
def inventory():
 rows=[]
 for parent in [OUT,OUT/'history']:
  for p in parent.iterdir():
   if not p.is_dir() or p.name in ['history','mcp','nomcp']:continue
   if not (p/'summary.json').is_file():continue
   entries=load(p/'summary.json')
   if not isinstance(entries,list):continue
   models=Counter()
   for e in entries:
    m=re.search(r'_5-iterations_(.+?)_'+re.escape(e.get('mode',''))+r'/results$',e.get('status',{}).get('output_dir') or '')
    models[m[1] if m else 'unknown']+=1
   rows.append(dict(path=str(p.relative_to(OUT)),n=len(entries),models=dict(models)))
 return rows

def plan():
 d=load(ROOT/'outputs/latest_batch_20261103/analysis_data.json')
 old=load(ROOT/'outputs/latest_batch_20261103/.build_20261105/before_refresh/analysis_data.json')
 rules=[r['rule_id'] for r in csv.DictReader((ROOT/'datasets/ha_selected_30.csv').open(encoding='utf-8-sig'))][:20]
 assert len(set(rules))==20
 snapshots=[]
 def add(mode,cases,model,stamp,primary,merge=False):
  assert len(cases)==20 and {c['rule'] for c in cases}==set(rules),(mode,len(cases))
  category='mcp' if mode.endswith('_mcp') else 'nomcp'
  dest=OUT/category/mode/(model+'_20examples_'+stamp)
  assert not dest.exists(),dest
  batches=sorted({c['batch'] for c in cases})
  if not merge:assert len(batches)==1,batches
  snapshots.append(dict(mode=mode,primary=primary,model_label=model,models=dict(Counter(c['model'] for c in cases)),destination=str(dest.relative_to(OUT)),original_batches=batches,cases=cases,merge=merge))
 for g in d['groups']:
  cs=[c for c in d['cases'] if c['mode']==g['mode']]
  assert len(g['models'])==1,g
  model=next(iter(g['models']))
  stamp=max(c['batch'].rsplit('_',2)[-2]+'_'+c['batch'].rsplit('_',2)[-1] for c in cs)
  add(g['mode'],cs,model,stamp,True,len(g['directories'])>1)
 for mode in ['rag_atomic_no_metaop_mcp','rag_whole_no_metaop_mcp']:
  cs=[c for c in old['cases'] if c['mode']==mode]
  label='gpt-5.6-luna_13examples_and_gpt-6-luna_7examples' if mode.startswith('rag_atomic') else 'gpt-6-luna'
  stamp=max(c['batch'].rsplit('_',2)[-2]+'_'+c['batch'].rsplit('_',2)[-1] for c in cs)
  add(mode,cs,label,stamp,False,len({c['batch'] for c in cs})>1)
 moves=[]
 retained={s['original_batches'][0]:s['destination'] for s in snapshots if not s['merge']}
 for p in OUT.iterdir():
  if p.name=='history':continue
  if p.is_dir():
   target=OUT/retained[p.name] if p.name in retained else OUT/'history'/p.name
  else:target=OUT/'history'/p.name
  if target.exists():
   target=target.with_name(target.name+'_archived_20261105')
   assert not target.exists(),target
  moves.append(dict(source=str(p),destination=str(target)))
 return dict(created=datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(),snapshots=snapshots,moves=moves,inventory=inventory())

def fingerprint(p):
 rows={}
 for base,dirs,files in os.walk(long(p)):
  for f in files:
   fp=Path(base)/f
   rows[str(fp.relative_to(long(p)))]=[fp.stat().st_size,hashlib.sha256(fp.read_bytes()).hexdigest()]
 return rows

def apply(p):
 BUILD.mkdir(exist_ok=True,parents=True);dump(BUILD/'plan.json',p)
 # Build merged versions from complete, explicitly selected rule records only.
 maps=[]
 for s in p['snapshots']:
  dest=OUT/s['destination'];inside(dest)
  if not s['merge']:continue
  dest.mkdir(parents=True)
  entries=[]
  for c in s['cases']:
   src=OUT/c['batch']/c['rule'];target=dest/c['rule']
   inside(src);inside(target)
   before=fingerprint(src)
   shutil.copytree(long(src),long(target))
   assert fingerprint(target)==before,src
   e=next(e for e in load(OUT/c['batch']/'summary.json') if e['rule_id']==c['rule'])
   entries.append(e)
   maps.append(dict(source=str(src),destination=str(target),kind='rule_copy',primary=s['primary']))
  dump(dest/'summary.json',entries)
 # Move complete native batches and all leftovers without altering their contents.
 for m in p['moves']:
  src=Path(m['source']);dst=Path(m['destination']);inside(src);inside(dst)
  dst.parent.mkdir(parents=True,exist_ok=True)
  assert not dst.exists(),dst
  os.rename(long(src),long(dst))
  maps.append(dict(source=str(src),destination=str(dst),kind='move'))
 manifests=[]
 for s in p['snapshots']:
  dest=OUT/s['destination'];entries=load(dest/'summary.json')
  assert len(entries)==20 and len({e['rule_id'] for e in entries})==20
  for e in entries:
   found=list(long(dest/e['rule_id']/s['mode']).glob('*/results'))
   assert len(found)==1,(dest,e['rule_id'])
   assert (found[0]/'iterative_metadata.json').is_file()
  metadata={k:v for k,v in s.items() if k!='cases'}
  metadata.update(examples=20,successes=sum(bool(e['status']['success']) for e in entries),created=p['created'])
  dump(dest/'整理来源.json',metadata)
  manifests.append(metadata)
 for bucket in ['nomcp','mcp']:
  dump(OUT/bucket/'实验索引.json',dict(created=p['created'],snapshots=[s for s in manifests if s['destination'].startswith(bucket+'/') or s['destination'].startswith(bucket+'\\')]))
 note='''# MCP实验目录说明

四个实验组分别放在同名目录下，模型和批次写在下一层目录名中。
primary=true为当前十组汇总采用的版本；其他保留版本只用于模型对比，不重复合计。

Atomic无MetaOp MCP没有完整20条纯6-luna运行。历史可比较版本为前13条5.6-luna加后7条6-luna，目录名明确标为混合模型。单独7条的原始批次保存在history。
Whole无MetaOp MCP同时保留最新完整20条5.6-luna和6-luna版本。
Atomic MCP、Whole MCP仅有完整5.6-luna版本。

合并目录的每条规则原始文件逐字节校验一致。summary.json按选中的20条原始记录合并，记录内/app容器路径仍保留原样。整理来源.json列出原批次；原分批和中断文件都保留在history。
'''
 (OUT/'mcp/目录说明.md').write_text(note,encoding='utf8')
 assert {q.name for q in OUT.iterdir()}=={'history','mcp','nomcp'}
 assert len([q for q in (OUT/'nomcp').iterdir() if q.is_dir()])==6
 assert len([q for q in (OUT/'mcp').iterdir() if q.is_dir()])==4
 dump(BUILD/'path_mapping.json',maps)
 dump(BUILD/'verification.json',dict(snapshots=manifests,top_level=['history','nomcp','mcp'],verified=True))
 print(json.dumps(dict(snapshots=[{k:s[k] for k in ['mode','model_label','destination','primary']} for s in manifests],moves=len(p['moves'])),ensure_ascii=True,indent=2))

if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('--apply',action='store_true');a=ap.parse_args()
 p=plan();BUILD.mkdir(exist_ok=True,parents=True);dump(BUILD/'plan.json',p)
 if a.apply:apply(p)
 else:print(json.dumps(dict(inventory=p['inventory'],planned=[{k:s[k] for k in ['mode','models','destination','primary','merge']} for s in p['snapshots']]),ensure_ascii=True,indent=2))
