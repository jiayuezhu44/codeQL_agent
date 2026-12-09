"""Execute the real Java AST query on a private task copy, with no model call."""
import argparse
import asyncio
import json
import logging
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from run_semgrep_java_isolated import copy_task_for_execution
from semgrep_java_runtime import phase1, planning_context


async def check(task_file, output):
    if output.exists():
        raise ValueError('Choose a new validation output directory')
    output.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix='semgrep-ast-check-') as temporary:
        private = copy_task_for_execution(task_file, Path(temporary)/'task')
        data = json.loads(private.read_text(encoding='utf-8'))
        task = SimpleNamespace(language='java', cases=[], rule_id=data['rule_id'],
                               source_dir=str(private.parent/data['source_dir']),
                               database_path=str(private.parent/data['database_dir']),
                               annotations_path=str(private.parent/data['annotations_file']))
        # Match the actual workflow's Java query pack.
        (output/'qlpack.yml').write_text(chr(10).join(['name: semgrep-java/ast-preflight',
            'version: 0.0.0', 'dependencies:', '  codeql/java-all: "*"', '']), encoding='utf-8')
        result = await phase1(SimpleNamespace(logger=logging.getLogger('ast-check')), task, str(output))
        if result.get('success'):
            context = planning_context(task, result)
            result['context_characters'] = len(context)
            result['samples'] = len(json.loads(Path(task.annotations_path).read_text())['samples'])
        (output/'validation.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
        print(json.dumps(result,indent=2),flush=True)
        return 0 if result.get('success') else 1


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--task',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    raise SystemExit(asyncio.run(check(a.task,a.output)))
