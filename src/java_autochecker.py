"""Java rule tasks with isolated case databases and aggregate feedback."""
import json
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

async def extract_ast(agent, task, output_dir):
    try:
        from .ast_extraction import run_codeql_query_with_bqrs, parse_codeql_csv_output, save_single_file_ast_nodes, CODEQL_PATH
    except ImportError:
        from ast_extraction import run_codeql_query_with_bqrs, parse_codeql_csv_output, save_single_file_ast_nodes, CODEQL_PATH
    root = Path(output_dir)
    query = root/'print_java_ast.ql'
    query.write_text('import java\nfrom Element e, Location l where l = e.getLocation() and e.fromSource() select e.toString(), e.getAQlClass(), l.getFile().getRelativePath(), l.getStartLine(), l.getEndLine(), l.getStartColumn(), l.getEndColumn()\n', encoding='utf-8')
    nodes = []
    try:
        for case in task.cases:
            database = Path(task.task_root)/case['database_dir']
            if not (database/'db-java').is_dir():
                raise ValueError(f'Missing Java database: {database}')
            content = await run_codeql_query_with_bqrs(str(query), str(database), output_dir, agent.logger, CODEQL_PATH)
            case_nodes = parse_codeql_csv_output(content, agent.logger)
            if not case_nodes:
                raise ValueError(f"No AST nodes for case {case['case_id']}")
            for node in case_nodes:
                node['file_path'] = case['case_id'] + '/' + node['file_path']
            nodes.extend(case_nodes)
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
