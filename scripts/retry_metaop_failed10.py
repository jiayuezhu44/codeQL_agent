import csv, json, re, subprocess
from datetime import datetime
from pathlib import Path
root=Path(__file__).resolve().parents[1]
old='metaop-java-retry-20261122_142206'
info=json.loads(subprocess.check_output(['docker','inspect',old]))[0]
summary=json.loads((root/'output/metaop-status-check/retry-summary.json').read_text())
failed={r['rule_id'] for r in summary if not r['status'].get('success') or r['exit_code']!=0}
assert len(failed)==40
rows=list(csv.DictReader((root/'datasets/metaop_java_all/prepared/rules.csv').open(encoding='utf-8-sig')))
indices=[str(i) for i,r in enumerate(rows,1) if r['rule_id'] in failed]
assert len(indices)==40
stamp=datetime.now().strftime('%Y%m%d_%H%M%S')
name='metaop-java-retry10-'+stamp
out=root/'output'/('metaop_java_retry10_'+stamp)
out.mkdir()
command=info['Config']['Cmd'][-1]
command=re.sub(r'--rows .*? --workers', '--rows '+' '.join(indices)+' --workers', command)
command=command.replace('--max-iteration 5','--max-iteration 10')
command=command.replace('--workers 2','--workers 1')
command=re.sub(r'--model\s+\S+', '--model gpt-5.6-luna', command)
args=['docker','create','--name',name]
for env in info['Config']['Env']: args+=['--env',env]
for m in info['Mounts']:
    source=str(out) if m['Destination']=='/app/output' else m['Source']
    args+=['--volume',source+':'+m['Destination']+('' if m['RW'] else ':ro')]
for opt in info['HostConfig'].get('SecurityOpt') or []: args+=['--security-opt',opt]
for host in info['HostConfig'].get('ExtraHosts') or []: args+=['--add-host',host]
network=info['HostConfig'].get('NetworkMode')
if network: args+=['--network',network]
if info['Config'].get('User'): args+=['--user',info['Config']['User']]
args+=['--workdir',info['Config']['WorkingDir'],info['Image'],'sh','-c',command]
subprocess.run(args,check=True,stdout=subprocess.DEVNULL)
subprocess.run(['docker','start',name],check=True)
report=dict(container=name,output=str(out),tasks=sorted(failed),max_iteration=10,workers=1,previous_container=old)
(out/'retry_manifest.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
