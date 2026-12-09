"""Print paired results without treating missing evaluations as zero errors."""
import argparse
import json
from pathlib import Path
from statistics import mean


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def summarize(batch):
    manifest = read(batch / 'experiment.json')
    details, groups = [], {}
    for mode in manifest['modes']:
        rows = []
        for rid in manifest['rules']:
            root = batch / rid / mode
            statuses = list(root.rglob('run_status.json'))
            metas = list(root.rglob('iterative_metadata.json'))
            if len(statuses) > 1 or len(metas) > 1:
                raise ValueError(f'Ambiguous repeated runs: {rid}/{mode}')
            status = read(statuses[0]) if statuses else None
            row = dict(rule_id=rid, mode=mode, completed=status is not None,
                       success=bool(status and status.get('success')), error=status.get('error') if status else 'missing run_status',
                       correct=None, samples=None, tokens=None, seconds=None,
                       compile_pass=None, compile_fail=None, compile_calls=None, rounds=None)
            if metas:
                meta = read(metas[0])['analysis_metadata']
                rounds = meta['total_iterations']
                directory = metas[0].parent
                row.update(tokens=meta['total_estimated_tokens'], seconds=meta['duration_seconds'], rounds=rounds,
                           compile_pass=sum(i.get('compilation_successful') is True for i in meta['iterations']),
                           compile_fail=sum(i.get('compilation_successful') is False for i in meta['iterations']))
                final = directory / f'evaluation_iter_{rounds}.json'
                if final.exists():
                    e = read(final)['evaluation']
                    row.update(correct=e['tp']+e['tn'], samples=e['num_positive_samples']+e['num_negative_samples'],
                               unmatched=e['num_unmatched_results'])
                calls = 0
                for log in directory.glob('phase3_iter_*_output.txt'):
                    for line in log.read_text(encoding='utf-8', errors='replace').splitlines():
                        try:
                            event = json.loads(line)
                        except ValueError:
                            continue
                        item = event.get('item', {})
                        if event.get('type') == 'item.completed' and item.get('type') == 'mcp_tool_call' and item.get('tool') == 'codeql_compile':
                            calls += 1
                row['compile_calls'] = calls
            rows.append(row)
        details.extend(rows)
        evaluated = [r for r in rows if r['samples'] is not None]
        metrics = [r for r in rows if r['tokens'] is not None]
        total_samples = sum(r['samples'] for r in evaluated)
        total_correct = sum(r['correct'] for r in evaluated)
        total_rounds = sum(r['rounds'] for r in metrics)
        complete = len(evaluated) == len(rows)
        groups[mode] = dict(planned_rules=len(rows), completed_rules=sum(r['completed'] for r in rows),
                            successful_rules=sum(r['success'] for r in rows), evaluated_rules=len(evaluated),
                            correct_on_available_evaluations=total_correct, samples_on_available_evaluations=total_samples,
                            sample_accuracy=(total_correct/total_samples if complete and total_samples else None),
                            metric_rules=len(metrics),
                            compile_pass=sum(r['compile_pass'] for r in metrics), compile_fail=sum(r['compile_fail'] for r in metrics),
                            compile_calls_per_round=(sum(r['compile_calls'] for r in metrics)/total_rounds if total_rounds else None),
                            mean_tokens=(mean(r['tokens'] for r in metrics) if metrics else None),
                            max_tokens=(max(r['tokens'] for r in metrics) if metrics else None),
                            mean_minutes=(mean(r['seconds']/60 for r in metrics) if metrics else None),
                            max_minutes=(max(r['seconds']/60 for r in metrics) if metrics else None))
    paired = []
    for rid in manifest['rules']:
        a = next((r for r in details if r['rule_id'] == rid and r['mode'] == 'rag_atomic_no_metaop_mcp'), None)
        b = next((r for r in details if r['rule_id'] == rid and r['mode'] == 'rag_atomic_mcp'), None)
        if a and b:
            change = 'incomplete' if not (a['completed'] and b['completed']) else ('improved' if b['success'] and not a['success'] else 'regressed' if a['success'] and not b['success'] else 'unchanged')
            paired.append(dict(rule_id=rid, change=change))
    return dict(groups=groups, paired=paired, details=details)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--batch', type=Path, required=True)
    a = p.parse_args()
    print(json.dumps(summarize(a.batch), ensure_ascii=False, indent=2))
