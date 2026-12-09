import json, subprocess
from pathlib import Path
from datetime import datetime
old='java20-rag-whole-no-metaop-mcp-20261123105419'
c=json.loads(subprocess.check_output(['docker','inspect',old]))[0]
assert c['State']['Status']!='running'
cmd=c['Config']['Cmd'][:]
cmd[cmd.index('--model')+1]='gpt-5.6-luna'
cmd[cmd.index('--modes')+1]='rag_atomic_no_metaop_mcp'
name='java20-atomic-56luna-'+datetime.now().strftime('%Y%m%d%H%M%S')
out=Path(__file__).resolve().parents[1]/'output'/name/'results'
out.mkdir(parents=True)
args=['docker','create','--name',name]
for v in c['Config']['Env']: args+=['--env',v]
for m in c['Mounts']:
    source=str(out) if m['Destination']=='/app/output' else m['Source']
    args+=['--volume',source+':'+m['Destination']+('' if m['RW'] else ':ro')]
for v in c['HostConfig'].get('SecurityOpt') or []: args+=['--security-opt',v]
for v in c['HostConfig'].get('ExtraHosts') or []: args+=['--add-host',v]
args+=['--network',c['HostConfig']['NetworkMode'],'--workdir',c['Config']['WorkingDir']]
if c['Config'].get('User'): args+=['--user',c['Config']['User']]
args += [c['Image']]+cmd
subprocess.run(args,check=True,stdout=subprocess.DEVNULL)
subprocess.run(['docker','start',name],check=True)
print('Model: gpt-5.6-luna; results:',out)
