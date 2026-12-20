"""Run five workflow/dataset groups in parallel; tasks within a group are serial."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
from datetime import datetime
import getpass
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import tomllib
import uuid

from common import save

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUTPUT_ROOT = ROOT / 'output' / 'token'
GROUP_KEY_ENVS = {
    ('python', 'autochecker_metaop'): 'FS_AUTOCHECKER_KEY',
    ('python', 'ours_metaop'): 'FS_OURS_PYTHON_KEY',
    ('java', 'qlcoder'): 'FS_QLCODER_KEY',
    ('java', 'ours_no_metaop'): 'FS_OURS_JAVA_NO_METAOP_KEY',
    ('java', 'ours_metaop'): 'FS_OURS_JAVA_KEY',
}


def batch_path(value, suite):
    if value is None:
        value = Path('first-success-' + suite + '-' +
                     datetime.now().strftime('%Y%m%d-%H%M%S') + '-' + uuid.uuid4().hex[:6])
    target = (value if value.is_absolute() else OUTPUT_ROOT / value).resolve()
    output_root = OUTPUT_ROOT.resolve()
    if target == output_root or not target.is_relative_to(output_root):
        raise ValueError('Batch must be a subdirectory of ' + str(output_root))
    return target


def method_result_root(value, dataset, method):
    """Resolve both normal batch layout and curated flat layout."""
    root = batch_path(value, dataset)
    candidates = [root / dataset / method, root / (dataset + '-' + method), root / method]
    matches = [path for path in candidates if path.is_dir()]
    if len(matches) != 1:
        raise RuntimeError(
            f'Expected one {dataset}/{method} result root below {root}: {matches}'
        )
    return matches[0]


def exact_result_total(method_root):
    results = []
    for task_dir in sorted(path for path in method_root.iterdir() if path.is_dir()):
        result_path = task_dir / 'result.json'
        if result_path.is_file():
            results.append(read(result_path))
    if not results:
        raise RuntimeError('No result.json files below ' + str(method_root))
    incomplete = [item.get('task_id') for item in results if not item.get('usage_complete')]
    return sum(int(item['observed_total_tokens']) for item in results), len(results), incomplete


def prepare_continuation(task, out):
    """Prepare a complete snapshot before publishing it; omit rebuilt Auto DBs."""
    source = Path(task['continue_source'])
    out = Path(out)
    if out.exists():
        if not (out / 'result_before_continuation.json').is_file():
            raise RuntimeError('Incomplete continuation snapshot; use a new batch: ' + str(out))
        return
    staging = out.with_name(out.name + '.preparing')
    if staging.exists():
        # A staging directory is never mounted into a worker or counted as a
        # result. It is therefore safe to rebuild after an interrupted copy.
        shutil.rmtree(staging)
    if task['method'] == 'autochecker_metaop':
        staging.mkdir(parents=True)
        # Native adapter rebuilds its database in native_continuation_* .
        # Preserve measurements and queries, not old CodeQL database caches.
        for item in source.iterdir():
            if item.is_file():
                shutil.copy2(item, staging / item.name)
        relative = Path('native') / task['task_id'] / (task['task_id'] + '.ql')
        (staging / relative).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source / relative, staging / relative)
    else:
        def ignore_rebuildable_results(directory, names):
            # Only these files are needed to reconstruct the iteration state.
            # The original result directory remains the immutable audit copy;
            # logs, prompts and CodeQL exports are rebuilt for later rounds.
            if Path(directory).name != 'results':
                return set()
            required = {'analysis_plan.txt', 'ast_nodes.csv'}
            return {
                name for name in names
                if not (
                    name in required
                    or (name.startswith('feedback_iter_') and name.endswith('.txt'))
                    or (name.startswith('plan_iter_') and name.endswith('.txt'))
                    or ('-query-iter-' in name and name.endswith('.ql'))
                )
            }

        shutil.copytree(source, staging, ignore=ignore_rebuildable_results)
    shutil.copy2(staging / 'result.json', staging / 'result_before_continuation.json')
    if (staging / 'console.log').is_file():
        shutil.copy2(staging / 'console.log', staging / 'console_before_continuation.log')
    staging.rename(out)


def incomplete_usage_count(task_dir):
    path = Path(task_dir) / 'events.jsonl'
    if not path.is_file():
        return 0
    count = 0
    for line in path.read_text(encoding='utf-8').splitlines():
        event = json.loads(line)
        if event.get('event') == 'usage' and not event.get('usage_complete'):
            count += 1
    return count


def finalize_autochecker_terminal_compile_error(out, max_rounds):
    """Keep the last evaluated Checker when the final working query is invalid."""
    result_path = out / 'result.json'
    result = read(result_path)
    message = str(result.get('error') or '')
    if 'codeql evaluation failed' not in message.lower():
        return False

    terminal_round = 0
    for path in out.glob('native_continuation_*_*'):
        try:
            terminal_round = max(terminal_round, int(path.name.rsplit('_', 1)[1]))
        except (IndexError, ValueError):
            continue
    if terminal_round < max_rounds:
        return False

    candidates = []
    for line in (out / 'events.jsonl').read_text(encoding='utf-8').splitlines():
        event = json.loads(line)
        if event.get('event') != 'candidate' or not event.get('compilation_successful'):
            continue
        raw_path = str(event.get('query_path') or '')
        path = Path(raw_path.replace('/results/', str(out) + os.sep))
        if path.is_file():
            matrix = event.get('confusion_matrix') or {}
            score = int(matrix.get('TP', 0)) + int(matrix.get('TN', 0))
            candidates.append((score, int(event.get('candidate_index') or 0), path, event))
    if not candidates:
        return False
    best_score = max(item[0] for item in candidates)
    _, candidate_index, candidate_path, event = min(
        (item for item in candidates if item[0] == best_score),
        key=lambda item: item[1],
    )
    save(out / 'terminal_checker_fallback.json', dict(
        reason='Final working Checker failed CodeQL evaluation after the round budget was exhausted',
        max_rounds=max_rounds,
        invalid_checker_error=message,
        fallback_candidate_index=candidate_index,
        fallback_checker=str(candidate_path),
        fallback_confusion_matrix=event.get('confusion_matrix'),
    ))
    result['status'] = 'exhausted'
    result['error'] = None
    result['terminal_checker_fallback'] = str(candidate_path)
    save(result_path, result)
    return True


def recover_autochecker_stream_error(task, out, max_rounds):
    """Build a per-sample checkpoint from an interrupted AutoChecker stream."""
    result = read(out / 'result.json')
    message = str(result.get('error') or '')
    lower_message = message.lower()
    recoverable_network_error = any(marker in lower_message for marker in (
        'response stream was interrupted',
        'openaiconnectionerror',
        'connection error',
        'upstream http/2 stream failed',
        'apierror',
    ))
    recovery_path = out / 'resume_recovery.json'
    console_path = out / 'console.log'
    lines = (console_path.read_text(encoding='utf-8', errors='replace').splitlines()
             if console_path.is_file() else [])
    augment = [index for index, line in enumerate(lines) if ' - Augment: ' in line]
    saved_recovery_error = (
        'is not failed by the stable checker' in lower_message
        or ('fileexists' in lower_message and 'native_continuation_' in lower_message)
        or (recoverable_network_error and not augment and recovery_path.is_file())
    )
    if saved_recovery_error:
        if not recovery_path.is_file():
            raise RuntimeError('Missing saved AutoChecker recovery state: ' + str(recovery_path))
        recovery = read(recovery_path)
        stable = Path(recovery['stable_checker'])
        working = Path(recovery['working_checker'])
        for path in (stable, working):
            if not path.is_file() or not path.resolve().is_relative_to(out.resolve()):
                raise RuntimeError('Invalid saved AutoChecker recovery path: ' + str(path))
        full_rounds = int(recovery['full_rounds'])
        completed = int(recovery['completed_rounds'])
        resumed = dict(task)
        resumed['continue_results'] = '/results/' + stable.relative_to(out).as_posix()
        resumed['continue_after'] = max_rounds - (full_rounds - completed)
        resumed['resume_stable_checker'] = resumed['continue_results']
        resumed['resume_working_checker'] = '/results/' + working.relative_to(out).as_posix()
        resumed['resume_case_name'] = str(recovery['case_name'])
        resumed['resume_next_round'] = int(recovery['next_round'])
        resumed['resume_full_rounds'] = full_rounds
        resumed['source_incomplete_usage_count'] = incomplete_usage_count(out)
        return resumed
    if not recoverable_network_error:
        raise RuntimeError('AutoChecker error is not a recoverable stream interruption: ' + message)
    before = read(out / 'result_before_continuation.json')
    full_rounds = max_rounds - int(task['continue_after'])
    if not augment:
        raise RuntimeError('Cannot recover AutoChecker sample state: no Augment marker')
    tail = lines[augment[-1]:]
    case_name = Path(tail[0].split(' - Augment: ', 1)[1].strip()).name
    completed = sum(
        1 for line in tail
        if 'LLM augment-neg attempt 1:' in line or 'LLM augment-pos attempt 1:' in line
    )
    next_round = completed + 1
    if not (1 <= next_round <= full_rounds):
        raise RuntimeError(
            f'Cannot recover AutoChecker round: next={next_round}, limit={full_rounds}'
        )

    events = [json.loads(line) for line in (out / 'events.jsonl').read_text(
        encoding='utf-8').splitlines()]
    candidates = [event for event in events if event.get('event') == 'candidate']
    added = candidates[int(before.get('candidate_count') or 0):]
    scored = []
    for event in added:
        matrix = event.get('confusion_matrix') or {}
        raw_path = str(event.get('query_path') or '')
        path = Path(raw_path.replace('/results/', str(out) + os.sep))
        if path.is_file():
            scored.append((int(matrix.get('TP', 0)) + int(matrix.get('TN', 0)),
                           int(event.get('candidate_index') or 0), path))
    if scored:
        best_score = max(item[0] for item in scored)
        stable = min(
            (item for item in scored if item[0] == best_score),
            key=lambda item: item[1],
        )[2]
    else:
        # The stream can fail before the first new candidate is evaluated. In
        # that case the frozen continuation seed remains the stable Checker.
        raw_seed = str(task.get('continue_results') or '')
        stable = Path(raw_seed.replace('/results/', str(out) + os.sep))
        if not stable.is_file() or not stable.resolve().is_relative_to(out.resolve()):
            raise RuntimeError(
                'Cannot recover AutoChecker stable Checker from candidate events or seed'
            )
    native_dirs = sorted(out.glob('native_continuation_*_*'))
    working = [root / task['task_id'] / (task['task_id'] + '.ql') for root in native_dirs]
    working = [path for path in working if path.is_file()]
    if not working:
        raise RuntimeError('Cannot recover AutoChecker working Checker')
    working = max(working, key=lambda path: path.stat().st_mtime_ns)

    backup = out / 'console_before_error_resume.log'
    if not backup.exists():
        shutil.copy2(out / 'console.log', backup)
    recovery = dict(case_name=case_name, completed_rounds=completed,
                    next_round=next_round, full_rounds=full_rounds,
                    stable_checker=str(stable), working_checker=str(working))
    save(out / 'resume_recovery.json', recovery)
    resumed = dict(task)
    resumed['continue_results'] = '/results/' + stable.relative_to(out).as_posix()
    resumed['continue_after'] = max_rounds - (full_rounds - completed)
    resumed['resume_stable_checker'] = resumed['continue_results']
    resumed['resume_working_checker'] = '/results/' + working.relative_to(out).as_posix()
    resumed['resume_case_name'] = case_name
    resumed['resume_next_round'] = next_round
    resumed['resume_full_rounds'] = full_rounds
    resumed['source_incomplete_usage_count'] = incomplete_usage_count(out)
    return resumed


def group_tasks(tasks):
    groups = {}
    for task in tasks:
        groups.setdefault((task['dataset'], task['method']), []).append(task)
    return groups


def resolve_group_keys(tasks, environ, prompt=getpass.getpass):
    shared = environ.get('MY_API_KEY', '').strip() or environ.get('OPENAI_API_KEY', '').strip()
    keys = {group: environ.get(GROUP_KEY_ENVS[group], '').strip() or shared
            for group in group_tasks(tasks)}
    if any(not value for value in keys.values()):
        fallback = prompt('API key for groups without an environment key (hidden): ').strip()
        if not fallback:
            raise ValueError('Empty API key')
        keys = {group: value or fallback for group, value in keys.items()}
    return keys


def run_groups(tasks, callback, workers, cancel):
    """Serialize each workflow and avoid concurrent writes to the same Java DB.

    When the next CVE is in use, pick another pending CVE in this group. All
    Java workflows can start immediately without sharing writable DB caches.
    """
    groups = group_tasks(tasks)
    database_locks = {t['task_id']: threading.Lock() for t in tasks if t['dataset'] == 'java'}

    def run_group(group, selected):
        pending = list(selected)
        completed = 0
        while pending and not cancel.is_set():
            acquired = None
            chosen = None
            for index, task in enumerate(pending):
                lock = database_locks.get(task['task_id']) if task['dataset'] == 'java' else None
                if lock is None or lock.acquire(blocking=False):
                    acquired, chosen = lock, pending.pop(index)
                    break
            if chosen is None:
                cancel.wait(0.1)
                continue
            try:
                if cancel.is_set():
                    break
                callback(chosen, completed + 1, len(selected))
                completed += 1
            finally:
                if acquired is not None:
                    acquired.release()
        return completed

    pool = ThreadPoolExecutor(max_workers=min(workers, len(groups)))
    futures = {pool.submit(run_group, group, selected): group for group, selected in groups.items()}
    failures = {}
    try:
        for future in as_completed(futures):
            group = futures[future]
            try:
                future.result()
            except Exception as exc:
                name = '/'.join(group)
                failures[name] = str(exc)
                print('Group stopped:', name, str(exc), flush=True)
    except BaseException:
        cancel.set()
        raise
    finally:
        pool.shutdown(wait=True, cancel_futures=True)
    return failures


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def only_unmounted_autochecker_sources_changed(changed, tasks, qlcoder_root):
    """Return true when an AutoChecker-only resume changed code it never mounts."""
    if {task['method'] for task in tasks} != {'autochecker_metaop'} or not changed:
        return False
    unmounted_roots = ((ROOT / 'src').resolve(), (qlcoder_root / 'src').resolve())
    return all(
        any(Path(path).resolve().is_relative_to(root) for root in unmounted_roots)
        for path in changed
    )


def select_tasks(args, protocol):
    tasks = []
    fingerprints = {}
    if args.suite in ('python', 'all'):
        with (ROOT / 'datasets/ha_selected_30.csv').open(encoding='utf-8-sig', newline='') as stream:
            rows = list(csv.DictReader(stream))
        with (args.autochecker_root / 'datasets/ours_python30/rules.csv').open(encoding='utf-8-sig', newline='') as stream:
            auto_rows = list(csv.DictReader(stream))
        selected = [(i, r) for i, r in enumerate(rows, 1) if r['rule_id'] not in protocol['python_exclude']]
        assert len(selected) == protocol['python_expected_rules'], 'PPT Python rule count mismatch'
        count = 0
        for index, row in selected:
            rid = row['rule_id']
            assert auto_rows[index - 1]['rule_id'] == rid, 'AutoChecker row mapping mismatch'
            base = ROOT / 'datasets/ha_selected_30/prepared' / rid
            auto = args.autochecker_root / 'datasets/ours_python30/prepared' / rid
            annotations = read(base / 'annotations.json')
            count += len(annotations['samples'])
            for filename in ('task.json', 'annotations.json'):
                assert digest(base / filename) == digest(auto / filename), 'Dataset differs: ' + rid + '/' + filename
                fingerprints[str(base / filename)] = digest(base / filename)
            for source in (base / 'source').rglob('*'):
                if source.is_file():
                    other = auto / 'source' / source.relative_to(base / 'source')
                    assert digest(source) == digest(other), 'Source differs: ' + str(source)
                    fingerprints[str(source)] = digest(source)
            tasks.extend(dict(dataset='python', task_id=rid, row=index, method=m)
                         for m in protocol['python_methods'])
        assert count == protocol['python_expected_samples'], 'PPT Python sample count mismatch: ' + str(count)
    if args.suite in ('java', 'all'):
        assert len(set(protocol['java_cves'])) == 20
        for cve in protocol['java_cves']:
            base = args.qlcoder_root / 'cves' / cve
            for filename in (cve + '.diff', cve + '-vul/codeql-database.yml', cve + '-fix/codeql-database.yml'):
                target = base / filename
                if not target.is_file():
                    raise FileNotFoundError('PPT 20-CVE dataset incomplete: ' + str(target))
                fingerprints[str(target)] = digest(target)
            tasks.extend(dict(dataset='java', task_id=cve, method=m) for m in protocol['java_methods'])
    if args.methods:
        unknown = set(args.methods) - {t['method'] for t in tasks}
        if unknown:
            raise ValueError('Methods not in selected PPT suite: ' + str(unknown))
        tasks = [t for t in tasks if t['method'] in args.methods]
    if getattr(args, 'task_ids', None):
        requested = set(args.task_ids)
        unknown = requested - {t['task_id'] for t in tasks}
        if unknown:
            raise ValueError('Unknown task IDs for selected suite/methods: ' + ', '.join(sorted(unknown)))
        tasks = [t for t in tasks if t['task_id'] in requested]
    if args.limit_tasks:
        ids = {dataset: list(dict.fromkeys(t['task_id'] for t in tasks if t['dataset'] == dataset))[:args.limit_tasks]
               for dataset in {t['dataset'] for t in tasks}}
        tasks = [t for t in tasks if t['task_id'] in ids[t['dataset']]]
    # Freeze source identities; a resumed batch must not silently switch workflow.
    sources = list((ROOT / 'src').rglob('*.py')) + list(HERE.glob('*.py'))
    sources += [args.autochecker_root / p for p in (
        'scripts/ours_python30.py', 'src/generator_codeql_uniform.py',
        'src/llm_interface/llm_provider.py', 'src/retriever/retriever_codeql_uniform.py')]
    sources += list((args.qlcoder_root / 'src').rglob('*.py'))
    for path in sources:
        if path.is_file():
            fingerprints[str(path)] = digest(path)
    return tasks, fingerprints


def docker_output(*args):
    proc = subprocess.run(['docker', *args], capture_output=True, text=True, encoding='utf-8', errors='replace')
    if proc.returncode:
        raise RuntimeError(proc.stderr.strip() or 'Docker command failed')
    return proc.stdout.strip()


def image_key(task):
    if task['method'] == 'autochecker_metaop':
        return 'autochecker'
    return 'qlcoder' if task['method'] == 'qlcoder' else 'ours_' + task['dataset']


def command(args, protocol, task, out, provider, name, images, preflight=False):
    method = task['method']
    cmd = ['docker', 'run', '--rm', '--name', name, '--security-opt', 'seccomp=unconfined']

    def mount(source, target, readonly=False):
        cmd.extend(['--mount', 'type=bind,source=' + str(source) + ',target=' + target + (',readonly' if readonly else '')])

    def env(name, value=None):
        cmd.extend(['-e', name if value is None else name + '=' + str(value)])

    mount(HERE, '/experiment', True)
    mount(out, '/results')
    mount(provider, '/provider', True)
    env('PYTHONDONTWRITEBYTECODE', '1')
    env('PYTHONUNBUFFERED', '1')
    env('PYTHONIOENCODING', 'utf-8')
    if method == 'autochecker_metaop':
        cmd += ['--user', 'root', '--workdir', '/root/code_check', '--entrypoint', '/usr/local/bin/python']
        mount(args.autochecker_root, '/root/code_check', True)
        env('PATH', '/usr/local/bin:/app/codeql_runtime/codeql:/usr/bin:/bin')
        env('OPENAI_API_KEY')
        env('OPENAI_BASE_URL')
        env('PYTHONPATH', '/root/code_check/src:/root/code_check')
        env('AUTOCHECKER_ROOT_DIR', '/root/code_check')
        env('AUTOCHECKER_EMBEDDING_MODEL', '/root/code_check/src/retriever/embedding_model/bge-large-en-v1.5')
        # SQLite/Chroma needs a writable store; this is the existing knowledge store.
        mount(args.autochecker_root / 'codeql_collect_uniform/chroma_ours_python30',
              '/root/code_check/codeql_collect_uniform/chroma_ours_python30')
        env('CHROMA_HOST', '')
        env('CHROMA_DB_PATH', '/root/code_check/codeql_collect_uniform/chroma_ours_python30')
        env('CODEQL_HOME', '/app/codeql_runtime/codeql')
        env('CODEQL_PATH', '/app/codeql_runtime/codeql/codeql')
        tail = ['-u', '/experiment/worker.py']
    elif method == 'qlcoder':
        cmd += ['--network', 'container:' + protocol['qlcoder_chroma_container'],
                '--workdir', '/app', '--entrypoint', 'python3']
        mount(args.qlcoder_root, '/app', True)
        # Analysis can create CodeQL database caches; queries/logs go to /results.
        mount(args.qlcoder_root / 'cves', '/app/cves')
        cmd += ['-v', 'qlcoder_uv_cache:/uv-cache',
                '-v', 'qlcoder_runtime_linux_932:/opt/codeql:ro',
                '-v', 'qlcoder_lsp_linux:/opt/codeql-lsp-mcp:ro']
        env('UV_CACHE_DIR', '/uv-cache')
        env('HOME', '/home/node')
        env('MY_API_KEY')
        env('OPENAI_API_KEY', '')
        env('PYTHONPATH', '/app/src:/app')
        env('CODEQL_HOME', '/opt/codeql')
        env('CODEQL_PATH', '/opt/codeql/codeql')
        env('CODEQL_LSP_MCP_PATH', '/opt/codeql-lsp-mcp')
        env('SECURITY_QLPACK_PATH', '/opt/codeql/qlpacks/codeql/java-queries/1.11.12/Security/CWE')
        env('LIBRARY_QLPACK_PATH', '/opt/codeql/qlpacks/codeql/java-all/9.3.2/semmle/code/java')
        env('CHROMA_HOST', '127.0.0.1')
        env('CHROMA_PORT', '8000')
        env('CHROMA_AUTH_TOKEN', 'test')
        tail = ['-u', '/experiment/worker.py']
    else:
        if task['dataset'] == 'java':
            cmd += ['--network', 'container:' + protocol['ours_chroma_container']]
        cmd += ['--workdir', '/app', '--entrypoint', 'python']
        mount(ROOT / 'src', '/app/src', True)
        mount(ROOT / 'scripts', '/app/scripts', True)
        mount(ROOT / 'runtime/chroma-cache', '/home/appuser/.cache/chroma')
        mount(provider / 'config.toml', '/home/appuser/.codex/config.toml', True)
        if task['dataset'] == 'java':
            mount(args.qlcoder_root, '/qlcoder', True)
            mount(args.qlcoder_root / 'cves', '/qlcoder/cves')
        else:
            mount(ROOT / 'datasets', '/app/datasets')
            mount(ROOT / 'knowledge_base/chroma_db', '/app/knowledge_base/chroma_db')
        env('HOME', '/home/appuser')
        env('CODEX_HOME', '/home/appuser/.codex')
        env('MY_API_KEY')
        env('CODEX_MODEL_PROVIDER', 'experiment_key')
        env('EXPERIMENT_OUTPUT_ROOT', '/results')
        env('CHROMA_HOST', '127.0.0.1' if task['dataset'] == 'java' else '')
        if task['dataset'] == 'python':
            env('CHROMA_DB_PATH', '/app/knowledge_base/chroma_db')
        env('CHROMA_PORT', '8000')
        env('CHROMA_AUTH_TOKEN', 'test')
        env('CODEQL_METAOP_COLLECTION', 'codeql_' + task['dataset'] + '_metaops')
        tail = ['-u', '/experiment/worker.py']
    cmd += [images[image_key(task)], *tail, '--dataset', task['dataset'], '--method', method,
            '--task-id', task['task_id'], '--model', protocol['model'],
            '--max-rounds', str(args.max_rounds)]
    if task.get('row'):
        cmd += ['--row', str(task['row'])]
    if preflight:
        cmd.append('--preflight')
    elif task.get('continue_results'):
        cmd += ['--continue-results', task['continue_results'],
                '--continue-after', str(task['continue_after'])]
    if task.get('token_cap') is not None:
        cmd += ['--token-cap', str(task['token_cap'])]
    if task.get('resume_next_round') is not None:
        cmd += ['--resume-stable-checker', task['resume_stable_checker'],
                '--resume-working-checker', task['resume_working_checker'],
                '--resume-case-name', task['resume_case_name'],
                '--resume-next-round', str(task['resume_next_round']),
                '--resume-full-rounds', str(task['resume_full_rounds'])]
    return cmd


def execute(cmd, log, env, cancel=None):
    print('Log:', log, flush=True)
    with Path(log).open('w', encoding='utf-8') as stream:
        kwargs = {'creationflags': subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == 'nt' else {}
        proc = subprocess.Popen(cmd, stdout=stream, stderr=subprocess.STDOUT, env=env, **kwargs)
        try:
            while True:
                if cancel is not None and cancel.is_set():
                    name = cmd[cmd.index('--name') + 1]
                    subprocess.run(['docker', 'stop', '--time', '20', name],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    return proc.wait()
                try:
                    return proc.wait(timeout=0.5)
                except subprocess.TimeoutExpired:
                    pass
        except KeyboardInterrupt:
            name = cmd[cmd.index('--name') + 1]
            subprocess.run(['docker', 'stop', '--time', '20', name], stdout=subprocess.DEVNULL)
            proc.wait()
            raise


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--suite', choices=['python', 'java', 'all'], default='all')
    p.add_argument('--max-rounds', type=int, default=15,
                   help='Positive cumulative native round limit; continuation runs only the delta')
    p.add_argument('--parallel-groups', type=int, choices=range(1, 6), default=5)
    p.add_argument('--methods', nargs='+')
    p.add_argument('--task-ids', nargs='+', help='Run only these task IDs within the selected suite and methods')
    p.add_argument('--limit-tasks', type=int, help='Tasks per dataset for smoke testing only')
    p.add_argument('--check-only', action='store_true', help='Validate datasets/runtime/knowledge; no LLM calls')
    p.add_argument('--plan-only', action='store_true', help='Validate local data and write the task list; no Docker')
    p.add_argument('--batch', type=Path, help='Batch name relative to output/token, or an absolute path inside it')
    p.add_argument('--resume', action='store_true', help='Skip completed tasks; refuses to restart partial trajectories')
    p.add_argument('--continue-failed-from', type=Path,
                   help='Select exhausted trajectories from this exact-usage result set and continue them')
    p.add_argument('--continue-native-from', type=Path,
                   help='Batch holding native trajectories when the selected result set is curated/flat')
    p.add_argument('--global-token-cap', type=int,
                   help='Maximum actual Token total across the complete baseline plus continuation')
    p.add_argument('--autochecker-root', type=Path, default=ROOT.parent / 'other_file/article/Autochecker/AutoChecker')
    p.add_argument('--qlcoder-root', type=Path, default=ROOT.parent / 'other_file/article/QLCoder/qlcoder')
    p.add_argument('--provider-config', type=Path, default=Path.home() / '.codex/config.toml')
    args = p.parse_args()
    if args.max_rounds < 1:
        p.error('--max-rounds must be positive')
    if args.limit_tasks is not None and args.limit_tasks < 1:
        p.error('--limit-tasks must be positive')
    if args.global_token_cap is not None and args.global_token_cap < 1:
        p.error('--global-token-cap must be positive')
    if args.global_token_cap is not None and not args.continue_failed_from:
        p.error('--global-token-cap currently requires --continue-failed-from')
    if args.resume and not args.batch:
        p.error('--resume requires --batch')
    protocol = read(HERE / 'ppt_protocol.json')
    protocol['max_rounds'] = args.max_rounds
    tasks, fingerprints = select_tasks(args, protocol)
    baseline_root = None
    baseline_total = None
    baseline_count = None
    baseline_incomplete = []
    if args.continue_failed_from:
        methods = set(args.methods or [])
        if args.suite != 'python' or methods not in ({'ours_metaop'}, {'autochecker_metaop'}):
            p.error('--continue-failed-from requires one Python method: ours_metaop or autochecker_metaop')
        method = next(iter(methods))
        baseline_root = method_result_root(args.continue_failed_from, 'python', method)
        native_root = method_result_root(args.continue_native_from or args.continue_failed_from,
                                         'python', method)
        baseline_total, baseline_count, baseline_incomplete = exact_result_total(baseline_root)
        if args.global_token_cap is not None and baseline_total >= args.global_token_cap:
            raise RuntimeError(
                f'Baseline already consumes {baseline_total:,} Tokens, reaching cap '
                f'{args.global_token_cap:,}'
            )
        continued = []
        for task in tasks:
            baseline_task = baseline_root / task['task_id']
            baseline_result_path = baseline_task / 'result.json'
            if not baseline_result_path.is_file():
                continue
            previous = read(baseline_result_path)
            if previous.get('status') != 'exhausted':
                continue
            previous_rounds = int(previous.get('max_rounds') or 0)
            if previous_rounds >= args.max_rounds:
                raise ValueError(
                    f'Continuation limit must exceed {previous_rounds} for {task["task_id"]}'
                )
            source_task = native_root / task['task_id']
            source_result_path = source_task / 'result.json'
            if not source_result_path.is_file():
                raise RuntimeError('Missing native source result: ' + str(source_result_path))
            source_result = read(source_result_path)
            for field in ('status', 'observed_total_tokens', 'usage_complete', 'max_rounds'):
                if source_result.get(field) != previous.get(field):
                    raise RuntimeError(
                        f'Curated/native mismatch for {task["task_id"]} field {field}: '
                        f'{previous.get(field)!r} != {source_result.get(field)!r}'
                    )
            task = dict(task)
            task['continue_source'] = str(source_task)
            task['continue_after'] = previous_rounds
            task['source_total_tokens'] = int(previous['observed_total_tokens'])
            task['source_incomplete_usage_count'] = incomplete_usage_count(source_task)
            if method == 'ours_metaop':
                native_dirs = list((source_task / 'native').glob('ql_agent_*/results'))
                if len(native_dirs) != 1:
                    raise RuntimeError(
                        f'Expected one saved native trajectory for {task["task_id"]}: {native_dirs}'
                    )
                task['continue_results'] = '/results/' + native_dirs[0].relative_to(source_task).as_posix()
            else:
                events_path = source_task / 'events.jsonl'
                if not events_path.is_file():
                    raise RuntimeError('Missing AutoChecker continuation events: ' + str(source_task))
                candidates = []
                for line in events_path.read_text(encoding='utf-8').splitlines():
                    event = json.loads(line)
                    if event.get('event') != 'candidate' or not event.get('query_path'):
                        continue
                    raw = str(event['query_path'])
                    query = Path(raw.replace('/results/', str(source_task) + os.sep))
                    if query.is_file() and event.get('compilation_successful', True):
                        candidates.append((int(event.get('candidate_index') or 0), query))
                if not candidates:
                    raise RuntimeError(
                        'Missing evaluated AutoChecker continuation candidate: ' + str(source_task)
                    )
                # Continue from the latest evaluated Checker. The native/<task>.ql
                # file is the pre-continuation seed and can be stale after later
                # native_continuation_* rounds.
                query = max(candidates, key=lambda item: item[0])[1]
                task['continue_results'] = '/results/' + query.relative_to(source_task).as_posix()
            continued.append(task)
        tasks = continued
        if not tasks:
            raise RuntimeError('No exhausted Python trajectories found in ' + str(baseline_root))
    batch = batch_path(args.batch, args.suite)
    old = None
    used_frozen_continuation_tasks = False
    if args.resume:
        old = read(batch / 'manifest.json')
        frozen_tasks = old.get('tasks') or []
        if frozen_tasks != tasks:
            def without_checker_path(items):
                normalized = []
                for item in items:
                    item = dict(item)
                    item.pop('continue_results', None)
                    normalized.append(item)
                return normalized

            if without_checker_path(frozen_tasks) == without_checker_path(tasks):
                # A batch that has already started must keep its original seed
                # Checker. New batches may use the improved latest-candidate
                # selection, but changing the seed mid-trajectory would mix two
                # different experiments.
                tasks = frozen_tasks
                used_frozen_continuation_tasks = True
                print('Using frozen continuation Checker paths for this resume.',
                      flush=True)
    print(f'Selected {len(tasks)} method/task runs. Batch: {batch}', flush=True)
    for group, selected in group_tasks(tasks).items():
        print(f'Group {"/".join(group)}: {len(selected)} tasks; key env: {GROUP_KEY_ENVS[group]}', flush=True)
    manifest = dict(protocol=protocol, tasks=tasks, fingerprints=fingerprints,
                    suite=args.suite, smoke=args.limit_tasks is not None,
                    parallel_groups=args.parallel_groups,
                    global_token_cap=args.global_token_cap,
                    baseline_total_tokens=baseline_total,
                    baseline_result_count=baseline_count,
                    baseline_incomplete_tasks=baseline_incomplete,
                    credential_envs={'/'.join(group): GROUP_KEY_ENVS[group] for group in group_tasks(tasks)})
    if args.resume:
        for key in manifest:
            if old.get(key) != manifest[key]:
                if key == 'fingerprints':
                    old_fingerprints = old.get(key) or {}
                    new_fingerprints = manifest[key]
                    changed = {
                        path: dict(before=old_fingerprints.get(path), after=new_fingerprints.get(path))
                        for path in set(old_fingerprints) | set(new_fingerprints)
                        if old_fingerprints.get(path) != new_fingerprints.get(path)
                    }
                    allowed = {
                        str(HERE / 'common.py'), str(HERE / 'run.py'), str(HERE / 'worker.py'),
                        str(HERE / 'test_measurement.py'),
                    }
                    recoverable = any(
                        any(marker in str(item.get('error') or '').lower() for marker in (
                            'response stream was interrupted',
                            'openaiconnectionerror',
                            'connection error',
                            'upstream http/2 stream failed',
                            'apierror',
                            'codeql evaluation failed',
                            'is not failed by the stable checker',
                            'native_continuation_',
                        ))
                        for path in batch.glob('python/autochecker_metaop/*/result.json')
                        for item in [read(path)]
                    )
                    recovery_changes = {
                        path: value for path, value in changed.items()
                        if recoverable and path in allowed
                    }
                    unmounted_changes = {
                        path: value for path, value in changed.items()
                        if path not in recovery_changes
                    }
                    unmounted_ok = (
                        not unmounted_changes or
                        only_unmounted_autochecker_sources_changed(
                            unmounted_changes, tasks, args.qlcoder_root)
                    )
                    ours_preparation_recovery = (
                        args.methods == ['ours_metaop']
                        and set(changed) <= {str(HERE / 'run.py')}
                        and any(batch.glob('python/ours_metaop/*.preparing'))
                    )
                    frozen_task_resume = (
                        used_frozen_continuation_tasks
                        and set(changed) <= {str(HERE / 'run.py')}
                    )
                    if changed and (
                        unmounted_ok or ours_preparation_recovery or frozen_task_resume
                    ):
                        save(batch / 'resume_fingerprint_change.json', dict(
                            reason=(
                                'Audited continuation preparation/recovery code changed; '
                                'model trajectory inputs and workflow sources are unchanged'
                            ),
                            recovery_changes=recovery_changes,
                            unmounted_changes=unmounted_changes,
                        ))
                        print('Allowing audited continuation resume fingerprint changes.',
                              flush=True)
                        continue
                raise RuntimeError('Resume differs from frozen manifest: ' + key)
    elif batch.exists():
        raise FileExistsError('Batch exists; use --resume or a new output directory: ' + str(batch))
    else:
        batch.mkdir(parents=True)
        save(batch / 'manifest.json', manifest)
    if args.plan_only:
        print('Local dataset validation passed; no containers or LLM calls started.')
        return 0
    images = {k: docker_output('image', 'inspect', protocol['images'][k], '--format', '{{.Id}}')
              for k in sorted({image_key(t) for t in tasks})}
    if args.resume and old.get('images') != images:
        raise RuntimeError('Docker images changed since batch creation')
    manifest['images'] = images
    save(batch / 'manifest.json', manifest)
    provider = batch / 'provider'
    config = tomllib.loads(args.provider_config.read_text(encoding='utf-8-sig'))
    original = config['model_providers'][config['model_provider']]
    routing = {k: original[k] for k in ('name', 'base_url', 'wire_api') if k in original}
    if not routing.get('base_url'):
        raise ValueError('Custom provider base_url missing')
    routing.update(env_key='MY_API_KEY', requires_openai_auth=False)
    provider_text = 'model_provider = "experiment_key"\n[model_providers.experiment_key]\n'
    provider_text += '\n'.join(k + ' = ' + json.dumps(v) for k, v in routing.items()) + '\n'
    if args.resume:
        if (provider / 'config.toml').read_text(encoding='utf-8') != provider_text:
            raise RuntimeError('Provider routing changed since batch creation')
    else:
        provider.mkdir()
        (provider / 'config.toml').write_text(provider_text, encoding='utf-8')
    env = dict(os.environ)
    # Preflight uses a non-secret placeholder only for constructors that require one.
    env.update(MY_API_KEY='preflight-no-api-call', OPENAI_API_KEY='preflight-no-api-call',
               OPENAI_BASE_URL=routing['base_url'])
    checked = set()
    for task in tasks:
        group = task['dataset'] + '-' + task['method']
        if group in checked:
            continue
        checked.add(group)
        out = batch / 'preflight' / group
        out.mkdir(parents=True, exist_ok=True)
        cmd = command(args, protocol, task, out, provider,
                      'fs-check-' + uuid.uuid4().hex[:10], images, True)
        print('Checking', group, flush=True)
        if execute(cmd, out / 'console.log', env):
            raise RuntimeError('Preflight failed; no experiments started. See ' + str(out / 'console.log'))
    if args.check_only:
        print('All preflights passed. No model requests made. Use a NEW batch directory for the real run.')
        return 0
    keys = resolve_group_keys(tasks, os.environ)
    cancel = threading.Event()
    summary_lock = threading.Lock()
    budget_lock = threading.Lock()
    budget_state = {'extra': 0}
    if args.resume and args.global_token_cap is not None:
        for task in tasks:
            result_path = batch / task['dataset'] / task['method'] / task['task_id'] / 'result.json'
            before_path = result_path.parent / 'result_before_continuation.json'
            if result_path.is_file() and before_path.is_file():
                current = read(result_path)
                before = read(before_path)
                if (int(current.get('candidate_count') or 0) > int(before.get('candidate_count') or 0)
                        or int(current.get('observed_total_tokens') or 0) > int(before.get('observed_total_tokens') or 0)):
                    budget_state['extra'] += max(
                        0, int(current['observed_total_tokens']) - int(task['source_total_tokens'])
                    )

    def run_task(task, number, group_total):
        group = (task['dataset'], task['method'])
        task_env = dict(env)
        task_env.update(MY_API_KEY=keys[group], OPENAI_API_KEY=keys[group])
        out = batch / task['dataset'] / task['method'] / task['task_id']
        if task.get('continue_source'):
            prepare_continuation(task, out)
        previous_task_extra = 0
        if args.resume and task.get('continue_source') and (out / 'result_before_continuation.json').is_file():
            current = read(out / 'result.json')
            before = read(out / 'result_before_continuation.json')
            progressed = (
                int(current.get('candidate_count') or 0) > int(before.get('candidate_count') or 0)
                or int(current.get('observed_total_tokens') or 0) > int(before.get('observed_total_tokens') or 0)
            )
            if progressed and current.get('status') in ('success', 'exhausted'):
                print('Skipping completed continuation', task['method'], task['task_id'], flush=True)
                return
            if progressed and current.get('status') == 'error' and task['method'] == 'autochecker_metaop':
                if finalize_autochecker_terminal_compile_error(out, args.max_rounds):
                    print('Final AutoChecker working query was invalid; keeping the last '
                          'evaluated candidate and marking the exhausted task complete:',
                          task['task_id'], flush=True)
                    return
                previous_task_extra = max(
                    0, int(current['observed_total_tokens']) - int(task['source_total_tokens'])
                )
                task = recover_autochecker_stream_error(task, out, args.max_rounds)
                print('Resuming interrupted AutoChecker sample', task['resume_case_name'],
                      'at round', task['resume_next_round'], 'of', task['resume_full_rounds'], flush=True)
        if (out / 'result.json').exists() and not task.get('continue_source'):
            print('Skipping completed', task['method'], task['task_id'], flush=True)
            return
        if out.exists() and any(out.iterdir()) and not task.get('continue_source'):
            raise RuntimeError('Partial task retained; cannot resume its internal state or count a restart as continuation: ' + str(out))
        out.mkdir(parents=True, exist_ok=True)
        name = 'fs-' + task['dataset'] + '-' + uuid.uuid4().hex[:12]
        if args.global_token_cap is not None:
            with budget_lock:
                remaining = args.global_token_cap - baseline_total - budget_state['extra']
            if remaining <= 0:
                print('Global Token cap reached; skipping', task['task_id'], flush=True)
                return
            task = dict(task)
            task['token_cap'] = task['source_total_tokens'] + remaining
        cmd = command(args, protocol, task, out, provider, name, images)
        save(out / 'launch.json', dict(task=task, container=name, command=cmd))
        print(f'[{number}/{group_total}] {task["dataset"]} / {task["method"]} / {task["task_id"]}', flush=True)
        code = execute(cmd, out / 'console.log', task_env, cancel)
        if cancel.is_set():
            return
        if not (out / 'result.json').exists():
            raise RuntimeError('Worker produced no measurement; group stopped: ' + str(out / 'console.log'))
        result = read(out / 'result.json')
        print('Result:', result['status'], 'tokens:', result['total_tokens'], flush=True)
        current_incomplete = incomplete_usage_count(out)
        new_incomplete = current_incomplete - int(task.get('source_incomplete_usage_count', 0))
        if args.global_token_cap is not None:
            extra = max(0, int(result['observed_total_tokens']) - int(task['source_total_tokens']))
            with budget_lock:
                budget_state['extra'] += max(0, extra - previous_task_extra)
                merged_total = baseline_total + budget_state['extra']
            save(batch / 'global_token_budget.json', dict(
                cap=args.global_token_cap, baseline=baseline_total,
                continuation=budget_state['extra'], merged_total=merged_total,
                remaining=max(0, args.global_token_cap - merged_total)))
            print('Global Token total:', merged_total, '/', args.global_token_cap, flush=True)
        with summary_lock:
            subprocess.run([sys.executable, str(HERE / 'summarize.py'), str(batch)], check=True)
        if code != 0 or result['status'] == 'error' or new_incomplete > 0:
            raise RuntimeError('Runtime/usage error; stopped to avoid spending on invalid measurements: ' + str(out))
    print(f'Starting {len(group_tasks(tasks))} groups with concurrency {args.parallel_groups}.', flush=True)
    failures = run_groups(tasks, run_task, args.parallel_groups, cancel)
    save(batch / 'group_failures.json', failures)
    subprocess.run([sys.executable, str(HERE / 'summarize.py'), str(batch)], check=True)
    if (not failures and args.continue_failed_from
            and args.methods == ['autochecker_metaop'] and baseline_count == 29):
        report = ROOT / 'scripts/report_python_autochecker_continuation.py'
        report_command = [
            sys.executable, str(report),
            '--baseline-auto-root', str(baseline_root),
            '--continuation-batch', str(batch),
            '--output-dir', str(batch / 'report'),
        ]
        report_process = subprocess.run(report_command, check=False)
        if report_process.returncode:
            save(batch / 'report_failure.json', dict(
                returncode=report_process.returncode,
                command=report_command,
                note='Experiment results are complete; only optional report generation failed.',
            ))
            print('Warning: experiment completed, but optional report generation failed. '
                  'See report_failure.json.', flush=True)
    print('Finished. Results:', batch)
    return 2 if failures else 0


if __name__ == '__main__':
    raise SystemExit(main())
