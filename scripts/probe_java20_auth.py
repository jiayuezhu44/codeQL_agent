"""Read-only authentication probe; never print credentials."""
import json, os, subprocess, sys
from pathlib import Path
info=json.loads(subprocess.check_output(['docker','inspect',sys.argv[1]]))[0]
env=os.environ.copy()
values=dict(x.split('=',1) for x in info['Config']['Env'])
env['MY_API_KEY']=values['MY_API_KEY']
mount=next(x for x in info['Mounts'] if x['Destination'].endswith('/.codex/config.toml'))
config=Path(mount['Source']).read_text(encoding='utf-8')
probe='''
import json,os,subprocess,tempfile,tomllib,urllib.request,urllib.error,threading,http.server
c=tomllib.loads(CONFIG)
p=c['model_providers'][c['model_provider']]
c['model_provider']='OpenAI'
key=os.environ['MY_API_KEY']
print('KEY_CHECK',dict(nonempty=bool(key),length=len(key),outer_whitespace=key!=key.strip(),has_whitespace=any(x.isspace() for x in key),ascii=key.isascii()),flush=True)
req=urllib.request.Request(p['base_url'].rstrip('/')+'/responses',data=json.dumps({'model':'gpt-5.6-luna','input':'Reply only OK','stream':False}).encode(),headers={'Authorization':'Bearer '+os.environ['MY_API_KEY'],'Content-Type':'application/json'})
try:
 with urllib.request.urlopen(req,timeout=30) as r: print('DIRECT_MODELS_HTTP',r.status,flush=True)
except urllib.error.HTTPError as e: print('DIRECT_MODELS_HTTP',e.code,e.read().decode().replace(os.environ['MY_API_KEY'],'[REDACTED]')[:600],flush=True)
with tempfile.TemporaryDirectory() as home:
 class Handler(http.server.BaseHTTPRequestHandler):
  def do_POST(self):
   print('HEADER_CHECK',{'authorization_matches':self.headers.get('Authorization')=='Bearer '+key,'x_api_key_matches':self.headers.get('x-api-key')==key,'actor_matches':self.headers.get('x-openai-actor-authorization')=='Bearer '+key,'header_names':list(self.headers.keys())},flush=True)
   self.send_response(400); self.end_headers(); self.wfile.write(b'probe complete')
  def log_message(self,*args): pass
 server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler)
 threading.Thread(target=server.serve_forever,daemon=True).start()
 os.environ['CODEX_HOME']=home
 args=['codex','exec','--skip-git-repo-check','--sandbox','read-only','--json','-m','gpt-5.6-luna','-c','model_provider='+json.dumps(c['model_provider'])]
 for k,v in p.items():
  val=str(v).lower() if isinstance(v,bool) else json.dumps(v)
  args+=['-c','model_providers.'+c['model_provider']+'.'+k+'='+val]
 args+=['-c','model_providers.'+c['model_provider']+'.experimental_bearer_token='+json.dumps(key), 'Reply only OK. Do not use tools.']
 args[-1:-1]=['-c','model_providers.'+c['model_provider']+'.base_url='+json.dumps('http://127.0.0.1:'+str(server.server_port)+'/v1')]
 args[-1:-1]=['-c','model_providers.'+c['model_provider']+'.http_headers={"Authorization"='+json.dumps('Bearer '+key)+',"x-api-key"='+json.dumps(key)+',"x-openai-actor-authorization"='+json.dumps('Bearer '+key)+'}']
 try:
  r=subprocess.run(args,capture_output=True,text=True,timeout=60)
  print('CODEX_EXIT',r.returncode)
  print((r.stdout+r.stderr).replace(os.environ['MY_API_KEY'],'[REDACTED]')[-3500:])
 except subprocess.TimeoutExpired: print('CODEX_TIMEOUT')
'''
code='CONFIG='+repr(config)+chr(10)+probe
r=subprocess.run(['docker','run','--rm','-i','-e','MY_API_KEY','--entrypoint','python',info['Config']['Image'],'-'],input=code,text=True,env=env)
sys.exit(r.returncode)
