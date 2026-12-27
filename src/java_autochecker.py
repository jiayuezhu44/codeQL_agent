"""Java rule tasks with isolated case databases and aggregate feedback."""
import asyncio
import hashlib
import json
import os
import tempfile
from pathlib import Path

def planning_context(task, ast_result):
    if not ast_result.get('success'):
        raise ValueError('Java AST extraction failed')
    parts = ['Use one semantic query for all cases. Never hard-code case IDs or filenames.']
    for case in task.cases:
        parts.append(f"Case {case['case_id']}: label={case['label']}")
        for path in sorted((Path(task.task_root)/case['source_dir']).rglob('*.java')):
            parts.append(path.name + '\n' + path.read_text(encoding='utf-8'))
    parts.append(Path(ast_result['output_files']['ast_csv']).read_text(encoding='utf-8'))
    return '\n\n'.join(parts)

def _sha256_file(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def _ast_cache_key(case, task, database, query_text, codeql_version):
    source_root = Path(task.task_root) / case['source_dir']
    sources = []
    for path in sorted(p for p in source_root.rglob('*.java') if p.is_file()):
        sources.append((path.relative_to(source_root).as_posix(), _sha256_file(path)))
    database_inputs = []
    for name in ('codeql-database.yml', 'baseline-info.json', 'src.zip'):
        path = database / name
        database_inputs.append((name, _sha256_file(path) if path.is_file() else None))
    identity = {'cache_schema': 'java-ast-v1', 'case_id': str(case['case_id']),
        'sources': sources, 'database_inputs': database_inputs, 'query': query_text,
        'codeql_version': codeql_version}
    encoded = json.dumps(identity, sort_keys=True, separators=(',', ':')).encode('utf-8')
    return hashlib.sha256(encoded).hexdigest()


def _load_cached_nodes(path):
    data = json.loads(path.read_text(encoding='utf-8'))
    required = {'element', 'node_type', 'file_path', 'start_line', 'end_line', 'start_column', 'end_column'}
    if not isinstance(data, list) or any(not isinstance(row, dict) or set(row) != required for row in data):
        raise ValueError('AST cache payload has an invalid schema')
    return data


def _store_cached_nodes(path, nodes):
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(nodes, ensure_ascii=False, separators=(',', ':'))
    fd, temporary = tempfile.mkstemp(prefix=path.name + '.', suffix='.tmp', dir=path.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


async def _codeql_version(codeql_path):
    process = await asyncio.create_subprocess_exec(codeql_path, 'version',
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
    stdout, stderr = await process.communicate()
    if process.returncode:
        raise RuntimeError(f'Could not read CodeQL version: {stderr.decode(errors="replace")}')
    return stdout.decode('utf-8', errors='replace').strip()


async def extract_ast(agent, task, output_dir):
    try:
        from .ast_extraction import run_codeql_query_with_bqrs, parse_codeql_csv_output, save_single_file_ast_nodes, CODEQL_PATH
    except ImportError:
        from ast_extraction import run_codeql_query_with_bqrs, parse_codeql_csv_output, save_single_file_ast_nodes, CODEQL_PATH
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    query_text = 'import java\nfrom Element e, Location l where l = e.getLocation() and e.fromSource() select e.toString(), e.getAQlClass(), l.getFile().getRelativePath(), l.getStartLine(), l.getEndLine(), l.getStartColumn(), l.getEndColumn()\n'
    query = root/'print_java_ast.ql'
    query.write_text(query_text, encoding='utf-8')
    nodes = []
    cache_root_value = os.environ.get('PI_AST_CACHE_DIR')
    cache_root = Path(cache_root_value) if cache_root_value else Path(task.task_root).parent / '.ast_cache'
    try:
        codeql_version = await _codeql_version(CODEQL_PATH)
        cache_root.mkdir(parents=True, exist_ok=True)
        cache_available = True
    except Exception as exc:
        agent.logger.warning('Java AST persistent cache unavailable; extracting normally: %s', exc)
        cache_available = False
        codeql_version = 'unavailable'
    try:
        for case in task.cases:
            database = Path(task.task_root)/case['database_dir']
            if not (database/'db-java').is_dir():
                raise ValueError(f'Missing Java database: {database}')
            cache_file = None
            case_nodes = None
            if cache_available:
                try:
                    cache_key = _ast_cache_key(case, task, database, query_text, codeql_version)
                    cache_file = cache_root / f'{cache_key}.json'
                    if cache_file.is_file():
                        case_nodes = _load_cached_nodes(cache_file)
                        agent.logger.info('Java AST cache hit: case=%s key=%s', case['case_id'], cache_key[:12])
                except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
                    agent.logger.warning('Ignoring invalid Java AST cache for case %s: %s', case['case_id'], exc)
                    case_nodes = None
            if case_nodes is None:
                content = await run_codeql_query_with_bqrs(str(query), str(database), output_dir, agent.logger, CODEQL_PATH)
                case_nodes = parse_codeql_csv_output(content, agent.logger)
                if not case_nodes:
                    raise ValueError(f"No AST nodes for case {case['case_id']}")
                if cache_available and cache_file is not None:
                    try:
                        _store_cached_nodes(cache_file, case_nodes)
                        agent.logger.info('Java AST cache stored: case=%s key=%s', case['case_id'], cache_file.stem[:12])
                    except OSError as exc:
                        agent.logger.warning('Could not persist Java AST cache for case %s: %s', case['case_id'], exc)
            for node in case_nodes:
                nodes.append({**node, 'file_path': case['case_id'] + '/' + node['file_path']})
        target = root/'ast_nodes.csv'
        save_single_file_ast_nodes(nodes, str(target))
        return dict(success=True, output=f'Java AST: {len(nodes)} nodes across {len(task.cases)} cases', output_files=dict(ast_csv=str(target)))
    except Exception as exc:
        return dict(success=False, error=str(exc))

async def run_task_evaluation(task, runner, **kwargs):
    if not getattr(task, 'cases', None):
        return await runner(**kwargs)
    totals = dict(tp=0, fp=0, tn=0, fn=0, num_results=0, num_positive_samples=0, num_negative_samples=0, num_unmatched_results=0, num_unlocalizable_results=0, case_count=len(task.cases))
    reports, failures = [], []
    missed_positive, hit_negative = [], []
    for case in task.cases:
        options = dict(kwargs)
        options.update(database_path=str(Path(task.task_root)/case['database_dir']), annotations_path=str(Path(task.task_root)/case['annotations_file']), output_dir=str(Path(kwargs['output_dir'])/'cases'/case['case_id']))
        Path(options['output_dir']).mkdir(parents=True, exist_ok=True)
        try:
            summary, result, ok = await runner(**options)
        except Exception as exc:
            summary, result, ok = str(exc), {}, False
        reports.append(dict(case_id=case['case_id'], success=ok, summary=summary, evaluation=result))
        if not ok:
            failures.append(case['case_id'])
            continue
        # A case is positive iff the query emits any alert; locations are diagnostic only.
        hit = result['num_results'] > 0
        positive = case['label'] == 1
        if (positive and not hit) or (not positive and hit):
            annotations = json.loads(Path(options['annotations_path']).read_text(encoding='utf-8'))
            samples = annotations.get('samples', [])
            # PMD scoring is case-level. Keep one annotation as the case locator,
            # without claiming that its anchor is an actual query alert location.
            sample = next((s for s in samples if s.get('label') == case['label']), {})
            detail = {key: sample[key] for key in
                      ('sample_id', 'file_path', 'anchor_line', 'start_line', 'end_line')
                      if key in sample}
            detail.update(case_id=case['case_id'], label=case['label'],
                          location_kind='annotation', source_dir=case['source_dir'])
            detail.setdefault('sample_id', case['case_id'])
            (missed_positive if positive else hit_negative).append(detail)
        totals['tp' if positive and hit else 'fn' if positive else 'fp' if hit else 'tn'] += 1
        totals['num_positive_samples' if positive else 'num_negative_samples'] += 1
        totals['num_results'] += result['num_results']
    tp, fp, fn, tn = (totals[k] for k in ('tp','fp','fn','tn'))
    totals.update(precision=tp/(tp+fp) if tp+fp else None, recall=tp/(tp+fn) if tp+fn else None, f1=2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None, failed_cases=failures, cases=reports)
    totals.update(missed_positive_samples=missed_positive, hit_negative_samples=hit_negative)
    target = Path(kwargs['output_dir'])/f"evaluation_iter_{kwargs['iteration_number']}.json"
    totals['evaluation_file'] = str(target)
    target.write_text(json.dumps(totals, ensure_ascii=False, indent=2), encoding='utf-8')
    # Keep nested per-case diagnostics on disk; expose compact FN/FP locators.
    feedback = {key: value for key, value in totals.items() if key != 'cases'}
    return json.dumps(feedback, ensure_ascii=False), totals, not failures
