"""Run full Phase 2 per batch, then reconcile the plans."""
import csv
import io
import json
import os
from pathlib import Path


def estimate(text):
    return (len(text.encode('utf-16-le')) + 7) // 8


def choose_strategy(prompt, limit):
    if not 1000 <= limit < 195840:
        raise ValueError('Phase 2 fixed input budget must be between 1000 and 195839')
    count = estimate(prompt)
    return dict(fixed_input_tokens=count, fixed_input_limit=limit,
                selected_strategy='batch' if count >= limit else 'inherit',
                estimator='utf16_length_div_4')


def batches(task, ast_path, cap, budget):
    cases = task.cases
    tables = {c['case_id']: io.StringIO() for c in cases}
    if not tables or len(tables) != len(cases) or min(cap, budget) < 1:
        raise ValueError('Expected unique AutoChecker cases and positive batch limits')
    with open(ast_path, encoding='utf-8-sig', newline='') as f:
        rows = csv.DictReader(f)
        for row in rows:
            key = row['file_path'].replace(chr(92), '/').split('/')[0]
            table = tables[key]
            writer = csv.DictWriter(table, fieldnames=rows.fieldnames, lineterminator='\n')
            if not table.tell():
                writer.writeheader()
            writer.writerow(row)
    ids, text = [], ''
    for case in cases:
        key = case['case_id']
        root = Path(task.task_root, case['source_dir'])
        files = sorted(root.rglob('*.java'))
        if not files or not tables[key].tell():
            raise ValueError(f'Missing source or AST for {key}')
        source = ''.join(f'{p.relative_to(root)}\n{p.read_text(encoding="utf-8")}\n' for p in files)
        block = f"Case {key} label={case['label']}\n{source}AST CSV\n{tables[key].getvalue()}\n"
        if estimate(block) > budget:
            raise ValueError(f'Case {key} requires BatchTokens >= {estimate(block)}')
        if ids and (len(ids) >= cap or estimate(text + block) > budget):
            yield ids, text
            ids, text = [], ''
        ids.append(key)
        text += block
    yield ids, text


async def analyze_batches(task, ast, output, invoke, original_prompt):
    groups = list(batches(task, ast['output_files']['ast_csv'], int(os.getenv('PI_BATCH_CASES', '20')),
                          int(os.getenv('PI_BATCH_TOKENS', '50000'))))
    plans = []
    for i, (ids, text) in enumerate(groups, 1):
        name = f'phase2_batch_{i:03d}'
        prompt = (original_prompt + '\n\n# Task Evidence\nUse one semantic query for all cases. '
                  'Never hard-code case IDs or filenames.\n' + text)
        result = await invoke(prompt, name)
        if not result['success']:
            raise RuntimeError(f"{name} failed: {result.get('stop_reason')}")
        plan = result['output'].strip()
        if not plan:
            raise ValueError(f'Empty plan: {name}')
        record = dict(case_ids=ids, evidence_tokens=estimate(text), plan=plan)
        Path(output, name + '.json').write_text(json.dumps(record, ensure_ascii=False), encoding='utf-8')
        plans.append(record)
    merged = json.dumps(plans, ensure_ascii=False)
    if estimate(merged) > 60000:
        raise ValueError('Phase 2 plans exceed 60000 estimated tokens')
    return ('Use all batch plans as evidence. Reconcile conflicts and generate one unified plan '
            'for all examples. Never hard-code IDs or filenames.\n' + merged)
