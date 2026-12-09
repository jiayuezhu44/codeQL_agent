"""Snapshot java/ and randomly select Java rules from a clean checkout.

This exports raw fixtures only. It does not infer Java AST ranges or create
CodeQL tasks. Missing tests and annotation warnings do not affect selection.
"""
import argparse
import hashlib
import json
import random
import re
import subprocess
import shutil
from pathlib import Path

import yaml


def git(repo, *args):
    return subprocess.check_output(
        ['git', '-c', 'safe.directory=' + str(repo), '-C', str(repo), *args], text=True, encoding='utf-8'
    ).strip()

def select(repo, output, count, seed):
    repo = repo.resolve()
    if count < 1:
        raise ValueError('count must be positive')
    if output.exists():
        raise ValueError(f'Output already exists; choose a new directory: {output}')
    commit = git(repo, 'rev-parse', 'HEAD')
    if git(repo, 'status', '--porcelain', '--untracked-files=all'):
        raise ValueError('Use a clean checkout so exported bytes match the commit')
    paths = sorted(git(repo, 'ls-files').splitlines())
    tracked = set(paths)
    candidates, excluded = [], []
    tag = re.compile(r'^\s*//\s*(ruleid|ok|todoruleid|todook)\s*:\s*(.*?)\s*$')
    for path in paths:
        if not path.startswith('java/') or Path(path).suffix not in ('.yaml', '.yml'):
            continue
        # Record the conventional fixture when present; do not filter on it.
        test_path = str(Path(path).with_suffix('.java')).replace('\\', '/')
        data = yaml.safe_load((repo / path).read_text(encoding='utf-8'))
        if not isinstance(data, dict):
            continue
        source = (repo / test_path).read_text(encoding='utf-8') if test_path in tracked else ''
        for rule in data.get('rules', []):
            if 'java' not in rule.get('languages', []):
                continue
            rule_id = rule['id']
            counts = dict(ruleid=0, ok=0, todoruleid=0, todook=0)
            for line in source.splitlines():
                match = tag.fullmatch(line)
                if match and rule_id in re.split(r'[,\s]+', match[2].strip()):
                    counts[match[1]] += 1
            record = dict(rule_id=rule_id, rule_file=path, test_file=test_path if test_path in tracked else None,
                          mode=rule.get('mode', 'search'), annotation_counts=counts)
            reason = None
            if counts['todoruleid'] or counts['todook']:
                reason = 'target_rule_has_todo_annotations'
            elif not counts['ruleid'] or not counts['ok']:
                reason = 'requires_explicit_positive_and_negative_annotations'
            if reason:
                excluded.append(dict(record, reason=reason))
            candidates.append(record)
    candidates.sort(key=lambda r: (r['rule_file'], r['rule_id']))
    ids = [r['rule_id'] for r in candidates]
    if len(ids) != len(set(ids)):
        raise ValueError('Duplicate candidate rule IDs; resolve before sampling')
    if len(candidates) < count:
        raise ValueError(f'Only {len(candidates)} eligible rules; requested {count}')
    chosen = random.Random(seed).sample(candidates, count)
    output.mkdir(parents=True)
    shutil.copytree(repo / 'java', output / 'all' / 'java')
    for record in chosen:
        files = []
        for key in ('rule_file', 'test_file'):
            path = record[key]
            if path is None:
                continue
            content = (repo / path).read_bytes()
            destination = output / 'raw' / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(content)
            files.append(dict(path=path, sha256=hashlib.sha256(content).hexdigest(),
                              url=f'https://github.com/semgrep/semgrep-rules/blob/{commit}/{path}'))
        record['files'] = files
    manifest = dict(repository='https://github.com/semgrep/semgrep-rules',
                    commit=commit, seed=seed, selected_count=len(chosen),
                    candidate_count=len(candidates),
                    selection_scope='All rules declaring language java under repository java/; no test-quality filtering before sampling',
                    records=chosen)
    for name, value in [('selection.json', manifest), ('candidates.json', candidates),
                        ('annotation_warnings.json', excluded)]:
        (output / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(dict(commit=commit, seed=seed, candidates=len(candidates),
                          selected=len(chosen), output=str(output)), indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--count', type=int, default=30)
    parser.add_argument('--seed', type=int, default=20261129)
    args = parser.parse_args()
    select(args.repo, args.output, args.count, args.seed)
