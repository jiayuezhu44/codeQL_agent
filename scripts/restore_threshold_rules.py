"""Restore two PMD rules as isolated, fixed-configuration tasks."""
import csv
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'datasets/autochecker_pmd_java'
PREP = DATA / 'prepared'

def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def main():
    rules = {x['rule_id']: x for x in map(json.loads, (DATA/'rules.jsonl').read_text(encoding='utf-8').splitlines())}
    groups = {}
    restored = []
    for case in map(json.loads, (DATA/'cases.jsonl').read_text(encoding='utf-8').splitlines()):
        original = case['rule_id']
        if original not in ('design/ExcessiveImports', 'design/ExcessivePublicCount'):
            continue
        props = {n.attrib['name']: n.text for n in ET.fromstring(case['test_xml']).iter() if n.tag.split('}')[-1] == 'rule-property'}
        assert set(props) == {'minimum'}
        rid = original.replace('/', '__')
        if original.endswith('ExcessivePublicCount') and props['minimum'] != '50':
            rid += '__minimum_' + props['minimum']
        groups.setdefault(rid, []).append((case, props))
    template = json.loads((PREP/'codestyle__UnnecessaryImport/task.json').read_text(encoding='utf-8'))
    for rid, entries in groups.items():
        root = PREP/rid
        if root.exists():
            raise ValueError(f'Refusing to overwrite {root}')
        records = []
        for case, props in entries:
            cid = case['test_id'].split('/')[-1].zfill(4)
            folder = root/'cases'/cid
            (folder/'source').mkdir(parents=True)
            match = re.search(r'public\s+class\s+(\w+)', case['code'])
            filename = (match.group(1) if match else 'TestCase') + '.java'
            assert case['code'].strip(), case['test_id']
            (folder/'source'/filename).write_text(case['code'], encoding='utf-8')
            label = int(case['expected_problems'] > 0)
            save(folder/'annotations.json', dict(schema_version=1, rule_id=rid, samples=[dict(sample_id=case['test_id'],rule_id=rid,file_path=filename,label=label,start_line=1,anchor_line=1,end_line=len(case['code'].splitlines()))]))
            save(folder/'task.json', dict(schema_version=1,language='java',rule_id=rid,source_dir='source',database_dir='database',annotations_file='annotations.json',rule_properties=props))
            records.append(dict(case_id=cid,original_test_id=case['test_id'],source_dir=f'cases/{cid}/source',database_dir=f'cases/{cid}/database',annotations_file=f'cases/{cid}/annotations.json',label=label,rule_properties=props))
            restored.append(case['test_id'])
        original = entries[0][0]['rule_id']
        props = entries[0][1]
        task = {k:v for k,v in template.items() if k.endswith('_collection')}
        task.update(schema_version=1,language='java',rule_id=rid,original_rule_id=original,rule_properties=props,description=rules[original]['description']+'\nEffective test configuration (overrides defaults): minimum='+props['minimum']+'. Apply this same threshold to every case in this task.',cases=records)
        task.update({k:records[0][k] for k in ('source_dir','database_dir','annotations_file')})
        save(root/'task.json',task)
    with (PREP/'rules.csv').open(encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    rows.extend(dict(rule_id=rid) for rid in groups)
    with (PREP/'rules.csv').open('w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=['rule_id']); writer.writeheader(); writer.writerows(rows)
    report=json.loads((PREP/'preparation_report.json').read_text(encoding='utf-8'))
    report['excluded_cases']=[x for x in report['excluded_cases'] if x not in restored]
    report['rules']=len(rows)
    report['cases']+=len(restored)
    report['restored_threshold_cases']=restored
    report['configuration_note']='ExcessivePublicCount has three fixed-threshold tasks (50, 2, 1). rules counts configuration tasks.'
    save(PREP/'preparation_report.json',report)
    print('Restored', len(restored), 'cases across', len(groups), 'configuration tasks')

if __name__ == '__main__':
    main()
