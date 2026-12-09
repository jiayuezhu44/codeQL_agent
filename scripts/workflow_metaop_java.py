"""Adapt knowledge_base/java_metaops to the existing workflow without src changes.

prepare: copy eligible cases into clean workflow inputs (no candidate QL).
build: delegate database creation to the existing Java builder.
run: delegate batch execution to the existing runner.

This adapter does NOT enforce QLL/API-only retrieval or cross-task isolation.
The existing no_metaop modes can still retrieve QL from shared collections.
"""
import argparse
import csv
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PREPARED = ROOT / 'datasets/metaop_java/prepared'


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def inside(root, relative):
    path = (root / relative).resolve()
    if not path.is_relative_to(root.resolve()) or path == root.resolve():
        raise ValueError(f'Path outside input directory: {relative}')
    return path


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def prepare(args):
    dataset, output = args.dataset.resolve(), args.prepared_dir.resolve()
    if output.exists():
        raise ValueError('Prepared directory already exists; choose a new directory')
    if output.is_relative_to(dataset) or dataset.is_relative_to(output):
        raise ValueError('Input and prepared directories must be separate')
    manifest = read_json(dataset / 'manifest.json')
    tasks, skipped, seen = [], [], set()
    # Validate every selected record before writing any output.
    for entry in manifest:
        rid = entry['meta_op_id']
        if not re.fullmatch(r'[A-Za-z0-9_-]+', rid) or rid in seen:
            raise ValueError(f'Invalid or duplicate ID: {rid}')
        seen.add(rid)
        if entry.get('workflow_eligible') is not True:
            skipped.append(rid)
            continue
        task_path = inside(dataset, entry['task_path'])
        original = read_json(task_path)
        if original.get('workflow_eligible') is not True or original.get('language') != 'java' or original.get('rule_id') != rid:
            raise ValueError(f'Inconsistent task metadata: {rid}')
        cases, payloads, targets = [], [], []
        source_cases = original['cases']
        if len(source_cases) != 2 or sorted(c['label'] for c in source_cases) != [0, 1]:
            raise ValueError(f'Expected one positive and one negative case: {rid}')
        for case in source_cases:
            label = case['label']
            side = 'positive' if label == 1 else 'negative'
            base = f'cases/{side}'
            source = inside(task_path.parent, case['source_dir'])
            files = [(p.relative_to(source).as_posix(), p.read_text(encoding='utf-8'))
                     for p in sorted(source.rglob('*.java'))
                     if p.resolve().is_relative_to(source.resolve())]
            if not files:
                raise ValueError(f'No Java sources: {source}')
            annotations = read_json(inside(task_path.parent, case['annotations_file']))
            samples = []
            for sample in annotations['samples']:
                if sample['label'] != label or sample['file_path'] not in {p for p, _ in files}:
                    raise ValueError(f'Invalid annotation: {rid}/{side}')
                samples.append(dict(sample_id=sample['sample_id'], rule_id=rid,
                    file_path=sample['file_path'], label=label,
                    start_line=sample['start_line'], end_line=sample['end_line'],
                    anchor_line=sample['anchor_line']))
                target = sample.get('target_relation', '').strip()
                if target and target not in targets:
                    targets.append(target)
            if not samples:
                raise ValueError(f'No annotations: {rid}/{side}')
            cases.append(dict(case_id=side, label=label, source_dir=base+'/source',
                              database_dir=base+'/database', annotations_file=base+'/annotations.json'))
            payloads.append((base, files, samples))
        description = '\n'.join(filter(None, [original.get('name'), original.get('original_english'), *targets]))
        if not description:
            raise ValueError(f'No natural-language description: {rid}')
        task = dict(schema_version=1, language='java', rule_id=rid, description=description,
                    cases=cases, **{k: cases[0][k] for k in ('source_dir', 'database_dir', 'annotations_file')})
        # Existing Java DB uses historical collection names; do not create indexes.
        task.update(qll_collection=args.qll_collection, python_stdlib_collection=args.api_collection,
                    local_queries_collection=args.qll_collection)
        tasks.append((rid, task, payloads))
    if not tasks:
        raise ValueError('No eligible tasks')
    report = dict(rules=len(tasks), cases=2*len(tasks), excluded=skipped,
                  source=str(dataset), prepared_dir=str(output))
    if not args.dry_run:
        output.mkdir(parents=True)
        for rid, task, payloads in tasks:
            save(output/rid/'task.json', task)
            for base, files, samples in payloads:
                for relative, text in files:
                    path = output/rid/base/'source'/relative
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(text, encoding='utf-8')
                save(output/rid/base/'annotations.json', dict(schema_version=1, rule_id=rid, samples=samples))
                save(output/rid/base/'task.json', dict(schema_version=1, language='java', rule_id=rid,
                     source_dir='source', database_dir='database', annotations_file='annotations.json'))
        with (output/'rules.csv').open('w', encoding='utf-8', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=['rule_id'])
            writer.writeheader()
            writer.writerows({'rule_id': rid} for rid, _, _ in tasks)
        save(output/'preparation_report.json', report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    prep = sub.add_parser('prepare', help='Create clean workflow inputs; never overwrite')
    prep.add_argument('--dataset', type=Path, default=ROOT/'knowledge_base/java_metaops')
    prep.add_argument('--qll-collection', default='codeql_local_queries')
    prep.add_argument('--api-collection', default='codeql_python_stdlib')
    build = sub.add_parser('build', help='Build independent Java case databases')
    build.add_argument('--codeql')
    build.add_argument('--parallel', action='store_true')
    build.add_argument('--max-workers', type=int, default=4)
    run = sub.add_parser('run', help='Run existing workflow; no new retrieval/isolation policy')
    selection = run.add_mutually_exclusive_group(required=True)
    selection.add_argument('--rows', type=int, nargs='+')
    selection.add_argument('--all', action='store_true')
    run.add_argument('--output-dir', type=Path, required=True)
    run.add_argument('--model', default='gpt-5.6-luna')
    run.add_argument('--max-iteration', type=int, default=5)
    run.add_argument('--workers', type=int, default=1)
    run.add_argument('--modes', nargs='+', choices=['rag_atomic_no_metaop_mcp', 'rag_whole_no_metaop_mcp', 'rag_whole_no_metaop_noql_mcp', 'rag_whole_noql_mcp'], default=['rag_whole_no_metaop_mcp'])
    run.add_argument('--use-codeql-compile-mcp', action='store_true')
    run.add_argument('--chroma-db-path', type=Path, default=ROOT/'knowledge_base/chroma_db_java')
    run.add_argument('--chroma-host', help='Explicit HTTP server instead of local Java Chroma')
    for command in (prep, build, run):
        command.add_argument('--prepared-dir', type=Path, default=DEFAULT_PREPARED)
        command.add_argument('--dry-run', action='store_true')
    args = parser.parse_args(argv)
    try:
        if args.action == 'prepare':
            return prepare(args)
        env = dict(os.environ)
        if args.action == 'build':
            cmd = [sys.executable, str(ROOT/'scripts/build_codeql_dbs.py'),
                   '--prepared-dir', str(args.prepared_dir.resolve()), '--max-workers', str(args.max_workers)]
            if args.codeql:
                cmd += ['--codeql', args.codeql]
            if args.parallel:
                cmd += ['--parallel']
        else:
            if args.output_dir.exists():
                raise ValueError('Use a fresh output directory')
            if not args.chroma_host and not args.chroma_db_path.is_dir():
                raise ValueError('Java Chroma directory missing; specify an existing database or --chroma-host')
            env.update(CHROMA_HOST=args.chroma_host or '', CHROMA_DB_PATH=str(args.chroma_db_path.resolve()))
            cmd = [sys.executable, str(ROOT/'scripts/run_pilot_experiments.py'),
                   '--csv', str(args.prepared_dir.resolve()/'rules.csv'),
                   '--prepared-dir', str(args.prepared_dir.resolve()), '--output-dir', str(args.output_dir.resolve()),
                   '--model', args.model, '--max-iteration', str(args.max_iteration), '--workers', str(args.workers), '--modes', *args.modes]
            cmd += ['--all'] if args.all else ['--rows', *map(str, args.rows)]
            cmd += ['--use-codeql-compile-mcp']
        if args.dry_run:
            cmd += ['--dry-run']
        return subprocess.run(cmd, cwd=ROOT, env=env).returncode
    except (ValueError, KeyError, OSError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    raise SystemExit(main())
