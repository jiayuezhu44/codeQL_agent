import sys, types
from pathlib import Path
source_dir = Path(__file__).resolve().parents[1] / 'src' / 'agent_backends'
payload = {name: (source_dir / (name + '.py')).read_text(encoding='utf-8')
           for name in ('java_prompt_examples', 'prompt_helpers_my6', 'codex_prompt_my6')}
for name, source in payload.items():
    module=types.ModuleType(name)
    sys.modules[name]=module
    exec(compile(source,name,'exec'),module.__dict__)
p=sys.modules['codex_prompt_my6']; h=sys.modules['prompt_helpers_my6']
task={'language':'java','rule_id':'test','description':'Get class name','working_dir':'/tmp/test'}
for ql in (False,True):
 for meta in (False,True):
  kw=dict(include_ql=ql,include_metaops=meta)
  texts=[p.phase2_with_rag_whole(task,metaop_collection='META',**kw),p.phase3_with_rag_whole(task,metaop_collection='META',qll_collection='codeql_local_queries',use_codeql_mcp=True,**kw),p.refinement_with_rag_whole(task,'feedback',2,metaop_collection='META',**kw)]
  for text in texts:
   if not ql:
    assert 'type=query' not in text and '"type": "query"' not in text,text
   if not meta: assert 'collection_name="META"' not in text
  assert '- Query structure:' in texts[0]
  assert 'type=library' in texts[1]
  for atomic in (False,True):
   out=h.phase2_rag_expected_output(atomic=atomic,**kw)
   assert '- Query structure:' in out
   if not ql: assert 'Matched QL:' not in out and 'Selected QL' not in out
   if not meta: assert 'Matched MetaOp:' not in out
print('PASS: syntax, all four source combinations, phase2/phase3/refinement, output templates')
