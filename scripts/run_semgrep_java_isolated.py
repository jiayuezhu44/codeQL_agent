"""Container entry: private knowledge copy, then the opt-in Java agent."""
import os
from pathlib import Path
import runpy
import shutil
import sys
import tempfile
import json
import stat
import traceback


def save_unhandled_error(kind, value, tb):
    """Preserve startup errors even when Docker removes the failed container."""
    output = Path(os.environ.get('EXPERIMENT_OUTPUT_ROOT', '/app/output'))
    try:
        output.mkdir(parents=True, exist_ok=True)
        (output/'startup_failure.txt').write_text(
            ''.join(traceback.format_exception(kind, value, tb)), encoding='utf-8')
    except OSError:
        pass
    sys.__excepthook__(kind, value, tb)


def copy_task_for_execution(task_file, destination):
    """Keep the seed immutable; CodeQL writes logs and cache locks in its copy."""
    task_file = Path(task_file).resolve()
    root = task_file.parent
    task = json.loads(task_file.read_text(encoding='utf-8'))
    if task.get('language') != 'java' or task.get('cases'):
        raise ValueError('Expected a Semgrep Java line-range task')
    for field in ('source_dir', 'database_dir', 'annotations_file'):
        if not (root/task[field]).resolve().is_relative_to(root):
            raise ValueError('Task path escapes its directory: ' + field)
    shutil.copytree(root, destination)
    database = destination/task['database_dir']
    for path in [database, *database.rglob('*')]:
        mode = path.stat().st_mode | stat.S_IWUSR
        if path.is_dir():
            mode |= stat.S_IXUSR
        path.chmod(mode)
    return destination/task_file.name

if __name__ == '__main__':
    sys.excepthook = save_unhandled_error
    seed = Path(os.environ.get('SEMGREP_JAVA_KB_SEED', '/kb-seed'))
    if not (seed / 'chroma.sqlite3').is_file():
        raise SystemExit('Java knowledge snapshot is missing')
    with tempfile.TemporaryDirectory(prefix='semgrep-java-kb-') as temporary:
        if '--task' not in sys.argv:
            raise SystemExit('Expected --task followed by a task.json path')
        index = sys.argv.index('--task') + 1
        if index >= len(sys.argv):
            raise SystemExit('--task requires a path')
        private_task = copy_task_for_execution(Path(sys.argv[index]), Path(temporary)/'task')
        sys.argv[index] = str(private_task)
        print('Using a private writable CodeQL database; seed remains read-only.', flush=True)
        private = Path(temporary) / 'chroma'
        print('Copying frozen knowledge into the private runtime...', flush=True)
        shutil.copytree(seed, private)
        os.environ['CHROMA_HOST'] = ''
        os.environ['CHROMA_DB_PATH'] = str(private)
        os.environ['CODEQL_METAOP_COLLECTION'] = 'codeql_java_metaops'
        # Remap only this private task, leaving archived snapshots and inputs intact.
        import sqlite3
        with sqlite3.connect(private/'chroma.sqlite3') as conn:
            names={r[0] for r in conn.execute('SELECT name FROM collections')}
        if 'codeql_java_guides' in names:
            task=json.loads(private_task.read_text(encoding='utf-8'))
            task.update(guides_collection='codeql_java_guides',
                python_stdlib_collection='codeql_java_stdlib',
                catalog_collection='codeql_java_ql_catalog',
                local_queries_collection='codeql_java_queries',qll_collection='codeql_java_libraries')
            private_task.write_text(json.dumps(task,ensure_ascii=False,indent=2),encoding='utf-8')
            from check_java_knowledge import check_java_knowledge
            print('Validating private Java knowledge retrieval...', flush=True)
            check_java_knowledge('rag_atomic_no_metaop_mcp' not in sys.argv)
        target = Path(__file__).with_name('run_semgrep_java_task.py')
        sys.argv[0] = str(target)
        runpy.run_path(str(target), run_name='__main__')
