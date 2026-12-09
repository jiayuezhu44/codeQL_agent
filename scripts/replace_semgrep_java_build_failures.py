"""Create a new dataset, reusing valid databases and build-testing replacements."""
import argparse
import copy
import csv
import hashlib
import json
import os
from pathlib import Path
import random
import shutil

from prepare_semgrep_java import prepare_record, within
from build_codeql_dbs import database_complete, process_task, source_digest


def save(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding='utf-8')


def repair(dataset, output, seed):
    if output.exists():
        raise ValueError('Choose a new output directory')
    manifest = json.loads((dataset/'selection.json').read_text(encoding='utf-8'))
    old_prepared = dataset/'prepared_java_v1'
    records = manifest['records']
    reusable, failed = [], []
    for r in records:
        root = old_prepared/r['rule_id']
        stamp = root/'database_build.json'
        valid = database_complete(root/'database', 'java') and stamp.exists()
        if valid:
            valid = json.loads(stamp.read_text())['source_sha256'] == source_digest(root/'source')
        (reusable if valid else failed).append(r)
    output.mkdir(parents=True)
    prepared = output/'prepared_java_v1'
    prepared.mkdir()
    shutil.copytree(dataset/'all', output/'all')
    validation = output/'candidate_validation'
    shutil.copytree(dataset/'all', validation/'selected')
    audit = dict(seed=seed, original_commit=manifest['commit'], reused=[r['rule_id'] for r in reusable],
                 failed_original=[r['rule_id'] for r in failed], changes=[], attempts=[], complete=False)
    save(output/'build_replacement_report.json', audit)
    for r in reusable:
        print('Reusing database: ' + r['rule_id'], flush=True)
        shutil.copytree(old_prepared/r['rule_id'], prepared/r['rule_id'])
    excluded = {r['rule_id'] for r in records}
    history = dataset/'replacement_report.json'
    if history.exists():
        excluded.update(x['old'] for x in json.loads(history.read_text())['changes'])
    candidates = json.loads((dataset/'candidates.json').read_text(encoding='utf-8'))
    pool = sorted([copy.deepcopy(r) for r in candidates if r['rule_id'] not in excluded], key=lambda r:(r['rule_file'],r['rule_id']))
    random.Random(seed).shuffle(pool)
    used, replacements = set(), {}
    for old in failed:
        for r in pool:
            rid = r['rule_id']
            if rid in used or r.get('mode','search') != old.get('mode','search'):
                continue
            used.add(rid)
            attempt = dict(rule_id=rid, replacing=old['rule_id'])
            audit['attempts'].append(attempt)
            print('Trying replacement: '+old['rule_id']+' -> '+rid, flush=True)
            try:
                r['files'] = []
                for path in [r['rule_file'], *r.get('test_files', [])]:
                    data = within(dataset/'all', path).read_bytes()
                    r['files'].append(dict(path=path, sha256=hashlib.sha256(data).hexdigest(),
                                           url=f"https://github.com/semgrep/semgrep-rules/blob/{manifest['commit']}/{path}"))
                task, annotations, sources, skipped = prepare_record(r, validation)
            except (ValueError, OSError, KeyError) as exc:
                attempt.update(status='preparation_failed', reason=str(exc))
                save(output/'build_replacement_report.json', audit)
                continue
            root = prepared/rid
            root.mkdir()
            save(root/'task.json', task)
            save(root/'annotations.json', annotations)
            save(root/'provenance.json', r)
            for path, data in sources.items():
                target = within(root/'source', path)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
            status, message = process_task(root/'task.json', os.environ.get('CODEQL_PATH', '/app/codeql_runtime/codeql/codeql'))
            attempt.update(status=status, message=message)
            save(output/'build_replacement_report.json', audit)
            print(status+': '+message, flush=True)
            if status != 'success':
                destination = output/'failed_candidates'/rid
                destination.parent.mkdir(exist_ok=True)
                # Both paths are newly created, task-owned directories under output.
                assert root.resolve().is_relative_to(output.resolve()) and destination.resolve().is_relative_to(output.resolve())
                root.rename(destination)
                continue
            replacements[old['rule_id']] = r
            audit['changes'].append(dict(old=old['rule_id'], new=rid, mode=r.get('mode','search')))
            save(output/'build_replacement_report.json', audit)
            break
        else:
            raise ValueError('No buildable replacement for '+old['rule_id'])
    updated = [replacements.get(r['rule_id'],r) for r in records]
    ready = []
    for r in updated:
        root = prepared/r['rule_id']
        labels = json.loads((root/'annotations.json').read_text())['samples']
        if not database_complete(root/'database','java'):
            raise ValueError('Final database check failed: '+r['rule_id'])
        ready.append(dict(rule_id=r['rule_id'], positives=sum(s['label'] for s in labels), negatives=sum(s['label']==0 for s in labels)))
        for file in r['files']:
            target = within(output/'selected',file['path'])
            target.parent.mkdir(parents=True, exist_ok=True)
            data = within(dataset/'all',file['path']).read_bytes()
            if hashlib.sha256(data).hexdigest() != file['sha256']:
                raise ValueError('Hash mismatch: '+file['path'])
            target.write_bytes(data)
    with (prepared/'rules.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=['rule_id']); w.writeheader()
        w.writerows(dict(rule_id=r['rule_id']) for r in updated)
    save(prepared/'preparation_report.json',dict(commit=manifest['commit'], seed=manifest['seed'], selected=len(updated), prepared=len(ready), ready=ready, blocked=[], policy='Strict preprocessing and actual CodeQL build verified; replacements documented'))
    save(output/'selection.json',dict(manifest, records=updated, build_replacement_seed=seed,
                                     selection_scope='Random selection with preprocessing/build-valid mode-matched replacements'))
    shutil.copyfile(dataset/'candidates.json',output/'candidates.json')
    if history.exists():
        shutil.copyfile(history,output/'previous_replacement_report.json')
    audit['complete']=True
    audit['finalised_databases']=len(updated)
    save(output/'build_replacement_report.json',audit)
    print(json.dumps(audit,ensure_ascii=False,indent=2),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--dataset',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--seed',type=int,default=20261129)
    a=p.parse_args()
    repair(a.dataset,a.output,a.seed)
