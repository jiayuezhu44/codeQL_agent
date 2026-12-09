"""Convert pinned Semgrep Java fixtures to existing line-range task schema.

Strict default: block ambiguous annotations, parser errors and target-rule TODOs.
No rule replacement, automatic source repairs or inferred negative labels.
"""
import argparse
import csv
import hashlib
import json
import re
from pathlib import Path

import yaml
from tree_sitter import Language, Parser
import tree_sitter_java

TAG = re.compile(r'^(?://|/\*)\s*(ruleid|ok|todoruleid|todook)\s*:\s*(.*?)\s*(?:\*/)?$', re.S)
COMMENTS = {'line_comment', 'block_comment'}


def walk(node):
    yield node
    for child in node.children:
        yield from walk(child)


def within(root, value):
    result = (root / value).resolve()
    if not result.is_relative_to(root.resolve()):
        raise ValueError(f'Path escapes dataset: {value}')
    return result


def extract(source, rule_id, filename):
    parser = Parser(Language(tree_sitter_java.language()))
    tree = parser.parse(source)
    if tree.root_node.has_error:
        errors = [f'{n.type}@{n.start_point.row + 1}' for n in walk(tree.root_node) if n.is_error or n.is_missing]
        raise ValueError('Java syntax errors: ' + ', '.join(errors[:8]))
    nodes = list(walk(tree.root_node))
    leaves = [n for n in nodes if not n.children and n.type not in COMMENTS]
    cleaned = bytearray(source)
    samples = []
    for comment in (n for n in nodes if n.type in COMMENTS):
        match = TAG.fullmatch(source[comment.start_byte:comment.end_byte].decode('utf-8'))
        if not match:
            continue
        # Remove all rule labels while preserving byte offsets and line breaks.
        for i in range(comment.start_byte, comment.end_byte):
            if cleaned[i] not in (10, 13):
                cleaned[i] = 32
        kind, ids = match.groups()
        if rule_id not in re.split(r'[,\s]+', ids.strip()):
            continue
        if kind.startswith('todo'):
            raise ValueError(f'TODO annotation requires review at line {comment.start_point.row + 1}')
        line_start = source.rfind(b'\n', 0, comment.start_byte) + 1
        if source[line_start:comment.start_byte].strip():
            raise ValueError(f'Inline annotation requires review at line {comment.start_point.row + 1}')
        following = next((n for n in leaves if n.start_byte >= comment.end_byte), None)
        if following is None:
            raise ValueError('Annotation has no following Java code')
        eligible = [n for n in nodes if n.start_byte == following.start_byte and
                    (n.type.endswith('_statement') or n.type.endswith('_declaration'))]
        if not eligible:
            eligible = [n for n in nodes if n.is_named and n.start_byte == following.start_byte
                        and n.type not in COMMENTS and n.type not in {'program', 'block', 'class_body'}]
        if not eligible:
            raise ValueError(f'No Java AST range at line {following.start_point.row + 1}')
        node = max(eligible, key=lambda n: n.end_byte)
        start = node.start_point.row + 1
        end = node.end_point.row + (1 if node.end_point.column else 0)
        if any(start <= s['end_line'] and s['start_line'] <= end for s in samples):
            raise ValueError(f'Overlapping labeled AST ranges at line {start}')
        samples.append(dict(rule_id=rule_id, sample_id=f'sample_{len(samples)+1:03d}',
                            label=int(kind == 'ruleid'), file_path=filename, anchor_line=start,
                            start_line=start, end_line=end))
    def tokens(root, data):
        return [(n.type, data[n.start_byte:n.end_byte]) for n in walk(root)
                if not n.children and n.type not in COMMENTS]
    result = bytes(cleaned)
    if tokens(tree.root_node, source) != tokens(parser.parse(result).root_node, result):
        raise ValueError('Removing annotation comments changed Java tokens')
    if not samples:
        raise ValueError('No explicit annotations for this rule')
    return result, samples


def prepare_record(record, dataset):
    rid = record['rule_id']
    if not re.fullmatch(r'[A-Za-z0-9_.-]+', rid) or rid in ('.', '..'):
        raise ValueError('Unsafe rule ID')
    raw = dataset / 'selected'
    for entry in record['files']:
        content = within(raw, entry['path']).read_bytes()
        if hashlib.sha256(content).hexdigest() != entry['sha256']:
            raise ValueError('Source hash mismatch: ' + entry['path'])
    rules = yaml.safe_load(within(raw, record['rule_file']).read_text(encoding='utf-8'))['rules']
    matching = [r for r in rules if r['id'] == rid]
    if len(matching) != 1 or not str(matching[0].get('message', '')).strip():
        raise ValueError('Expected exactly one rule with a message')
    # Same description policy as the existing Python preparer: rule message only.
    task = dict(schema_version=1, language='java', rule_id=rid, description=matching[0]['message'],
                source_dir='source', database_dir='database', annotations_file='annotations.json',
                metaop_collection='codeql_java_metaops')
    annotations, sources, skipped = [], {}, []
    for test in record.get('test_files', []):
        if test.endswith('.fixed.java'):
            skipped.append(test)
            continue
        # Preserve relative file paths for exact SARIF matching and avoid basename collisions.
        name = Path(test).as_posix()
        clean, labels = extract(within(raw, test).read_bytes(), rid, name)
        for label in labels:
            label['sample_id'] = f'sample_{len(annotations)+1:03d}'
            annotations.append(label)
        sources[name] = clean
    if not sources or not any(s['label'] == 1 for s in annotations):
        raise ValueError('No ordinary fixture with explicit positive samples')
    return task, dict(schema_version=1, rule_id=rid,
                      match_policy='alert_start_line_in_inclusive_range', samples=annotations), sources, skipped


def prepare(dataset, output):
    if output.exists():
        raise ValueError(f'Output exists; use a new directory: {output}')
    manifest = json.loads((dataset / 'selection.json').read_text(encoding='utf-8'))
    records = manifest['records']
    if len({r['rule_id'] for r in records}) != len(records):
        raise ValueError('Duplicate selected rule IDs')
    output.mkdir(parents=True)
    ready, blocked = [], []
    for record in records:
        try:
            task, annotations, sources, skipped = prepare_record(record, dataset)
        except (ValueError, OSError, KeyError, yaml.YAMLError) as exc:
            blocked.append(dict(rule_id=record['rule_id'], reason=str(exc)))
            continue
        root = output / record['rule_id']
        root.mkdir()
        for filename, data in [('task.json', task), ('annotations.json', annotations), ('provenance.json', record)]:
            (root / filename).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
        for name, content in sources.items():
            path = root / 'source' / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        positive = sum(s['label'] for s in annotations['samples'])
        ready.append(dict(rule_id=record['rule_id'], positives=positive,
                          negatives=len(annotations['samples'])-positive, skipped_autofix_files=skipped))
    with (output / 'rules.csv').open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=['rule_id'])
        writer.writeheader()
        writer.writerows({'rule_id': r['rule_id']} for r in ready)
    report = dict(commit=manifest['commit'], seed=manifest['seed'], selected=len(records),
                  prepared=len(ready), ready=ready, blocked=blocked,
                  policy='Strict Java AST ranges; TODO/parser/overlap errors block the rule; no replacement; message-only description as Python baseline')
    (output / 'preparation_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return int(bool(blocked))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--dataset', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    raise SystemExit(prepare(a.dataset, a.output))
