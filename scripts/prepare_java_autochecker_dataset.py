"""Prepare default-configuration PMD cases, one database per case."""
import argparse
import csv
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def prepare(dataset, output):
    if output.exists():
        raise ValueError(f"Output already exists: {output}")
    rules = {r['rule_id']: r for r in map(json.loads, (dataset / 'rules.jsonl').read_text(encoding='utf-8').splitlines())}
    groups, excluded = {}, []
    for case in map(json.loads, (dataset / 'cases.jsonl').read_text(encoding='utf-8').splitlines()):
        xml = ET.fromstring(case['test_xml'])
        if any(n.tag.split('}')[-1] == 'rule-property' for n in xml.iter()):
            excluded.append(case['test_id'])
            continue
        groups.setdefault(case['rule_id'], []).append(case)
    output.mkdir(parents=True)
    def save(path, value):
        path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    for original, cases in groups.items():
        rule_id = original.replace('/', '__')
        root = output / rule_id
        root.mkdir()
        records = []
        for index, case in enumerate(cases, 1):
            relative = f'cases/{index:04d}'
            folder = root / relative
            source = folder / 'source'
            source.mkdir(parents=True)
            match = re.search(r'public\s+(?:(?:abstract|final|sealed|strictfp)\s+)*(?:class|interface|enum|record|@interface)\s+(\w+)', case['code'])
            filename = (match.group(1) if match else 'TestCase') + '.java'
            (source / filename).write_text(case['code'], encoding='utf-8')
            sample = dict(sample_id=case['test_id'], rule_id=rule_id, file_path=filename, label=int(case['expected_problems'] > 0), start_line=1, anchor_line=1, end_line=max(1, len(case['code'].splitlines())))
            save(folder / 'annotations.json', dict(schema_version=1, rule_id=rule_id, samples=[sample]))
            record = dict(case_id=f'{index:04d}', original_test_id=case['test_id'], source_dir=relative+'/source', database_dir=relative+'/database', annotations_file=relative+'/annotations.json', label=sample['label'])
            records.append(record)
            save(folder / 'task.json', dict(schema_version=1, language='java', rule_id=rule_id, source_dir='source', database_dir='database', annotations_file='annotations.json'))
        rule = rules[original]
        description = rule['description']
        xml = ET.fromstring(rule['rule_xml'])
        defaults = [ET.tostring(n, encoding='unicode') for n in xml.iter() if n.tag.split('}')[-1] == 'properties']
        if defaults:
            description += '\nDefault rule configuration:\n' + '\n'.join(defaults)
        task = dict(schema_version=1, language='java', rule_id=rule_id, original_rule_id=original, description=description, cases=records, **{k: records[0][k] for k in ('source_dir','database_dir','annotations_file')})
        task.update(catalog_collection='codeql_java_ql_catalog', guides_collection='codeql_java_guides', python_stdlib_collection='codeql_java_stdlib', local_queries_collection='codeql_java_queries', qll_collection='codeql_java_libraries')
        save(root / 'task.json', task)
    with (output / 'rules.csv').open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=['rule_id'])
        writer.writeheader()
        writer.writerows({'rule_id': key.replace('/', '__')} for key in groups)
    report = dict(rules=len(groups), cases=sum(map(len, groups.values())), excluded_cases=excluded)
    save(output / 'preparation_report.json', report)
    return report

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dataset', type=Path, default=ROOT/'datasets/autochecker_pmd_java')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    report = prepare(args.dataset, args.output or args.dataset/'prepared')
    print(f"Prepared {report['rules']} rules, {report['cases']} cases")
