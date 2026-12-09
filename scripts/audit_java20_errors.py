import json,re,collections
from pathlib import Path
root=Path('//?/D:/other/inclassProject/codeQL_agent')
out=root/'output/java20-metaop-audit-20261130'
rows=json.loads((out/'usage.json').read_text(encoding='utf-8'))
errors=[]
counts=collections.Counter()
for row in rows:
 for file in (root/row['result_dir']).glob('*_output.txt'):
  for line,raw in enumerate(file.read_text(encoding='utf-8').splitlines(),1):
   e=json.loads(raw)
   if e.get('type')!='item.completed':continue
   item=e.get('item',{})
   if item.get('type') not in ['mcp_tool_call','command_execution']:continue
   tool=item.get('tool',item.get('type'))
   counts[(row['group'],tool)]+=1
   text=json.dumps(item.get('result',item.get('aggregated_output','')),ensure_ascii=False)
   if item.get('status')=='failed' or item.get('error') or item.get('exit_code',0) or re.search(r'Error executing|timed? out|timeout|isError.{0,5}true',text,re.I):
    errors.append(dict(group=row['group'],rule=row['rule'],file=str(file.relative_to(root)),line=line,tool=tool,status=item.get('status'),error=item.get('error'),result=text,arguments=item.get('arguments',item.get('command'))))
(out/'errors.json').write_text(json.dumps(errors,ensure_ascii=False,indent=2),encoding='utf-8')
print('CALLS',counts)
other=[e for e in errors if 'does not exist' not in e['result']]
print('ERRORS',len(errors),'NON_COLLECTION',len(other))
print('COUNTS',collections.Counter((e['group'],e['tool']) for e in other))
for e in other[:30]:
 print(json.dumps({k:v for k,v in e.items() if k not in ['result','arguments']},ensure_ascii=True),e['result'][:800])
