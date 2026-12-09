"""Replace blocked rules reproducibly, preserving the original dataset."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import random
import shutil
import tempfile

from prepare_semgrep_java import prepare, prepare_record, within


def replace(dataset, output, excluded, seed):
    if output.exists():
        raise ValueError('Output already exists: ' + str(output))
    manifest = json.loads((dataset/'selection.json').read_text(encoding='utf-8'))
    candidates = json.loads((dataset/'candidates.json').read_text(encoding='utf-8'))
    selected_ids = {r['rule_id'] for r in manifest['records']}
    if not set(excluded) <= selected_ids or len(excluded) != len(set(excluded)):
        raise ValueError('Excluded IDs must be unique members of the original selection')
    pool = sorted((copy.deepcopy(r) for r in candidates if r['rule_id'] not in selected_ids),
                  key=lambda r: (r['rule_file'], r['rule_id']))
    random.Random(seed).shuffle(pool)
    changes, attempts, replacements, used = [], [], {}, set()
    with tempfile.TemporaryDirectory(prefix='semgrep-replacements-') as folder:
        staging = Path(folder)
        shutil.copytree(dataset/'all', staging/'selected')
        for old in manifest['records']:
            if old['rule_id'] not in excluded:
                continue
            for candidate in pool:
                rid = candidate['rule_id']
                # Preserve the initial search/taint composition.
                if rid in used or candidate.get('mode','search') != old.get('mode','search'):
                    continue
                used.add(rid)
                try:
                    files = []
                    for path in [candidate['rule_file'], *candidate.get('test_files', [])]:
                        content = within(dataset/'all', path).read_bytes()
                        files.append(dict(path=path, sha256=hashlib.sha256(content).hexdigest(),
                                          url=f"https://github.com/semgrep/semgrep-rules/blob/{manifest['commit']}/{path}"))
                    candidate['files'] = files
                    task, annotations, sources, skipped = prepare_record(candidate, staging)
                except (ValueError, OSError, KeyError) as exc:
                    attempts.append(dict(rule_id=rid, accepted=False, reason=str(exc)))
                    continue
                attempts.append(dict(rule_id=rid, accepted=True))
                replacements[old['rule_id']] = candidate
                changes.append(dict(old=old['rule_id'], new=rid, mode=candidate.get('mode','search'),
                                    positives=sum(s['label'] for s in annotations['samples']),
                                    negatives=sum(s['label']==0 for s in annotations['samples'])))
                break
            else:
                raise ValueError('No compatible replacement for ' + old['rule_id'])
    records = [replacements.get(r['rule_id'], r) for r in manifest['records']]
    output.mkdir(parents=True)
    shutil.copytree(dataset/'all', output/'all')
    for record in records:
        for entry in record['files']:
            source = within(dataset/'all', entry['path'])
            if hashlib.sha256(source.read_bytes()).hexdigest() != entry['sha256']:
                raise ValueError('Original file hash mismatch: ' + entry['path'])
            target = within(output/'selected', entry['path'])
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
    updated = dict(manifest, records=records, replacement_seed=seed,
                   selection_scope='Original random sample with mode-matched random replacements passing strict preprocessing',
                   original_selection_sha256=hashlib.sha256((dataset/'selection.json').read_bytes()).hexdigest())
    (output/'selection.json').write_text(json.dumps(updated, ensure_ascii=False, indent=2), encoding='utf-8')
    shutil.copyfile(dataset/'candidates.json', output/'candidates.json')
    audit = dict(seed=seed, source=str(dataset), changes=changes, attempts=attempts,
                 criterion='Pass existing strict Java preprocessing; no model or detection-result selection; retain search/taint counts')
    (output/'replacement_report.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding='utf-8')
    status = prepare(output, output/'prepared_java_v1')
    print(json.dumps(audit, ensure_ascii=False, indent=2))
    return status


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--dataset', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--exclude', nargs='+', required=True)
    p.add_argument('--seed', type=int, default=20261130)
    a = p.parse_args()
    raise SystemExit(replace(a.dataset, a.output, a.exclude, a.seed))
