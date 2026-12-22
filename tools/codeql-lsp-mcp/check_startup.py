"""Local integration smoke check; no model calls."""
import asyncio, os, json, tempfile
from pathlib import Path
import subprocess
def processes():
    raw=subprocess.check_output(["powershell.exe","-NoProfile","-Command","Get-CimInstance Win32_Process | Select-Object ProcessId,ParentProcessId,Name | ConvertTo-Json -Compress"],text=True)
    return json.loads(raw)

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
ROOT=Path(__file__).resolve().parents[2]
async def main():
    scratch=tempfile.TemporaryDirectory(prefix='codeql-mcp-check-')
    query_dir=Path(scratch.name)
    (query_dir/'qlpack.yml').write_text('name: local/mcp-smoke\nversion: 0.0.0\ndependencies:\n  codeql/python-all: "*"\n')
    env=dict(os.environ, CODEQL_PATH=str(ROOT/'codeql_runtime/codeql/codeql.exe'))
    before={p["ProcessId"] for p in processes()}
    server=StdioServerParameters(command='node',args=[str(Path(__file__).parent/'dist/index.js')],env=env,cwd=str(query_dir))
    children=[]
    async with stdio_client(server) as (read,write):
        async with ClientSession(read,write) as session:
            await session.initialize()
            names=[t.name for t in (await session.list_tools()).tools]
            print('TOOLS',json.dumps(names),flush=True)
            uri=(query_dir/'mcp-smoke-invalid.ql').as_uri()
            opened=await asyncio.wait_for(session.call_tool('codeql_open_file',{'file_uri':uri,'content':'import python\nfrom Name n where n.nonexistentMcpSmokePredicate() select n'}),timeout=60)
            print('OPEN_RESPONSE',str(opened)[:500],flush=True)
            result=await asyncio.wait_for(session.call_tool('codeql_diagnostics',{'file_uri':uri}),timeout=110)
            print('DIAGNOSTICS_RESPONSE',str(result)[:1600],flush=True)
            assert 'nonexistentMcpSmokePredicate' in str(result), 'Python pack was not resolved'
            known={os.getpid()}
            rows=processes()
            for _ in range(8):
                known.update(p["ProcessId"] for p in rows if p["ParentProcessId"] in known)
            children=[p for p in rows if p["ProcessId"] in known and p["ProcessId"] not in before]
    await asyncio.sleep(2)
    after={p["ProcessId"] for p in processes()}
    alive=[p for p in children if p["ProcessId"] in after]
    print('SURVIVING_CHILDREN',alive,flush=True)
    # Only clean processes created by this smoke check.
    for p in reversed(alive):
        subprocess.run(["taskkill","/PID",str(p["ProcessId"]),"/T","/F"],capture_output=True)
asyncio.run(main())
