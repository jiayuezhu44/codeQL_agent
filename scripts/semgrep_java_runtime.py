"""Opt-in Java hooks; original Python/AutoChecker source files are untouched."""
import json
from pathlib import Path


def labeled_sources(task):
    root = Path(task.source_dir).resolve()
    data = json.loads(Path(task.annotations_path).read_text(encoding='utf-8'))
    if data.get('schema_version') != 1 or data.get('rule_id') != task.rule_id:
        raise ValueError('Invalid annotation schema/rule ID')
    samples = data['samples']
    if not samples or len({s['sample_id'] for s in samples}) != len(samples):
        raise ValueError('Empty or duplicate annotations')
    result = []
    files = sorted(root.rglob('*.java'))
    for source in files:
        relative = source.relative_to(root).as_posix()
        text = source.read_text(encoding='utf-8')
        labels = [s for s in samples if s['file_path'] == relative]
        for s in labels:
            if s['rule_id'] != task.rule_id or type(s['label']) is not int or s['label'] not in (0, 1):
                raise ValueError('Invalid sample label')
            if not 1 <= s['start_line'] <= s['anchor_line'] <= s['end_line'] <= len(text.splitlines()):
                raise ValueError('Invalid sample range')
        result.append((dict(rule_id=task.rule_id, file_path=relative, text=text), labels))
    if sum(len(labels) for _, labels in result) != len(samples):
        raise ValueError('Annotation points to a missing Java source file')
    return result


def planning_context(task, ast_result):
    from task_context import render_labeled_source
    if not ast_result.get('success'):
        raise ValueError('Java AST extraction failed')
    ast = Path(ast_result['output_files']['ast_csv']).read_text(encoding='utf-8')
    if not ast.strip():
        raise ValueError('Empty Java AST')
    return '\n\n'.join(render_labeled_source(source, labels) for source, labels in labeled_sources(task)) + '\n\n## AST Evidence\n' + ast


async def phase1(agent, task, output_dir):
    from ast_extraction import run_codeql_query_with_bqrs, parse_codeql_csv_output, save_single_file_ast_nodes, CODEQL_PATH
    from build_codeql_dbs import database_complete
    try:
        if task.language != 'java' or getattr(task, 'cases', []):
            raise ValueError('This entry point requires a Java line-range task without AutoChecker cases')
        if not database_complete(Path(task.database_path), 'java'):
            raise ValueError('Java database is not finalised')
        root = Path(output_dir)
        query = root / 'print_semgrep_java_ast.ql'
        query.write_text('import java\nfrom Element e, Location l where l = e.getLocation() and e.fromSource() select e.toString(), e.getAQlClass(), l.getFile().getRelativePath(), l.getStartLine(), l.getEndLine(), l.getStartColumn(), l.getEndColumn()\n', encoding='utf-8')
        content = await run_codeql_query_with_bqrs(str(query), task.database_path, output_dir, agent.logger, CODEQL_PATH)
        nodes = parse_codeql_csv_output(content, agent.logger)
        if not nodes:
            raise ValueError('No Java AST nodes extracted')
        for source, samples in labeled_sources(task):
            per_file = [n for n in nodes if n['file_path'] == source['file_path']]
            if not per_file:
                raise ValueError('No extracted AST for ' + source['file_path'])
            for s in samples:
                if not any(s['start_line'] <= n['start_line'] <= s['end_line'] for n in per_file):
                    raise ValueError('No extracted AST starting in sample range: ' + s['sample_id'])
        target = root / 'ast_nodes.csv'
        save_single_file_ast_nodes(nodes, str(target))
        return dict(success=True, output=f'Java AST: {len(nodes)} nodes', output_files=dict(ast_csv=str(target)))
    except Exception as exc:
        return dict(success=False, error=str(exc))
