"""Summarize first-success measurements; missing tokens remain missing."""
import argparse
import csv
import json
from pathlib import Path
import statistics

from common import save


def summarize(batch):
    batch = Path(batch)
    manifest = json.loads((batch / 'manifest.json').read_text(encoding='utf-8'))
    rows, groups = [], {}
    for task in manifest['tasks']:
        path = batch / task['dataset'] / task['method'] / task['task_id'] / 'result.json'
        result = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
        first = result.get('first_success') or {}
        row = dict(dataset=task['dataset'], method=task['method'], task_id=task['task_id'],
            status=result.get('status', 'pending'), success=result.get('success', False),
            round_unit=result.get('round_unit'), first_success_attempt=first.get('attempt'),
            first_success_tokens=first.get('total_tokens'), first_success_seconds=first.get('elapsed_seconds'),
            total_tokens=result.get('total_tokens'), observed_total_tokens=result.get('observed_total_tokens'),
            usage_complete=result.get('usage_complete', False), error=result.get('error'))
        rows.append(row)
        groups.setdefault(task['dataset'], {}).setdefault(task['method'], []).append(row)
    report = {}
    for dataset, methods in groups.items():
        successful = [{r['task_id'] for r in rs if r['success']} for rs in methods.values()]
        common = set.intersection(*successful) if len(methods) >= 2 else set()
        # Use identical paired tasks even when one successful run lacks usage.
        measurable = [{r['task_id'] for r in rs if r['success'] and r['first_success_tokens'] is not None}
                      for rs in methods.values()]
        paired = common & set.intersection(*measurable) if measurable else set()
        data = dict(common_success_tasks=sorted(common), paired_measurable_tasks=sorted(paired), methods={})
        for method, rs in methods.items():
            vals = [r['first_success_tokens'] for r in rs if r['task_id'] in paired]
            times = [r['first_success_seconds'] for r in rs if r['task_id'] in paired]
            observed = sum(r['observed_total_tokens'] or 0 for r in rs)
            complete = all(r['usage_complete'] and r['status'] != 'pending' for r in rs)
            checkpoint_counts = None if method == 'autochecker_metaop' else {
                str(n): sum(r['success'] and (r['first_success_attempt'] or 10**9) <= n for r in rs)
                for n in manifest['protocol']['checkpoints'] if n <= manifest['protocol']['max_rounds']}
            data['methods'][method] = dict(total_tasks=len(rs), success=sum(r['success'] for r in rs),
                completed=sum(r['status'] != 'pending' for r in rs),
                errors=sum(r['status'] == 'error' for r in rs),
                missing_usage=sum(r['status'] != 'pending' and not r['usage_complete'] for r in rs),
                success_at_outer_attempt=checkpoint_counts,
                paired_tasks=len(vals), paired_first_tokens_mean=statistics.mean(vals) if vals else None,
                paired_first_tokens_median=statistics.median(vals) if vals else None,
                paired_first_seconds_mean=statistics.mean(times) if times else None,
                total_tokens_including_failures=observed if complete else None,
                observed_tokens_lower_bound=observed)
        report[dataset] = data
    save(batch / 'comparison.json', report)
    with (batch / 'per_task.csv').open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]) if rows else ['task_id'])
        writer.writeheader()
        writer.writerows(rows)
    print('Updated comparison.json and per_task.csv:', batch)
    return report


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('batch', type=Path)
    summarize(p.parse_args().batch)
