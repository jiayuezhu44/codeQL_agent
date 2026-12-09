"""Read-only JDBC failure diagnosis using a temporary CodeQL database copy."""
import argparse
import asyncio
import logging
from pathlib import Path
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from run_semgrep_java_isolated import copy_task_for_execution
from ast_extraction import run_codeql_query_with_bqrs

async def main(task, output):
    output.mkdir(parents=True,exist_ok=False)
    (output/'qlpack.yml').write_text(chr(10).join(['name: diagnosis/jdbc','version: 0.0.0','dependencies:','  codeql/java-all: "*"','']))
    query=output/'calls.ql'
    query.write_text(chr(10).join([
        'import java',
        'string methodName(MethodCall c) { result = c.getMethod().getName() or not exists(c.getMethod()) and result = "NO_RESOLVED_METHOD" }',
        'from MethodCall c',
        'where c.getLocation().getStartLine() in [31, 32]',
        'select c.toString(), methodName(c), c.getLocation().getStartLine()',
    ]))
    with tempfile.TemporaryDirectory(prefix='jdbc-diagnosis-') as t:
        copied=copy_task_for_execution(task,Path(t)/'task')
        csv=await run_codeql_query_with_bqrs(str(query),str(copied.parent/'database'),str(output),logging.getLogger(__name__))
        (output/'calls.csv').write_text(csv,encoding='utf-8')
        print(csv,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--task',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    asyncio.run(main(a.task,a.output))
