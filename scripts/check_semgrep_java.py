"""Read-only preflight for prepared Java tasks and collection routing."""
import argparse
import csv
import json
import sqlite3
from pathlib import Path
from build_codeql_dbs import database_complete, source_digest

COLLECTIONS = ['codeql_java_guides', 'codeql_ql_reference', 'codeql_java_stdlib',
               'codeql_java_queries', 'codeql_java_libraries', 'codeql_java_ql_catalog', 'codeql_java_metaops']


def check(prepared, knowledge, allow_partial=False):
    report = json.loads((prepared / 'preparation_report.json').read_text(encoding='utf-8'))
    if report['blocked'] and not allow_partial:
        raise ValueError('Blocked rules exist; review preparation_report.json and explicitly use --allow-partial')
    rows = list(csv.DictReader((prepared / 'rules.csv').open(encoding='utf-8')))
    if not rows or [r['rule_id'] for r in rows] != [r['rule_id'] for r in report['ready']]:
        raise ValueError('rules.csv differs from preparation report')
    for row in rows:
        root = prepared / row['rule_id']
        task = json.loads((root / 'task.json').read_text(encoding='utf-8'))
        if task['language'] != 'java' or task.get('cases') or task['metaop_collection'] != 'codeql_java_metaops':
            raise ValueError('Wrong task type or MetaOp routing')
        if not database_complete(root / task['database_dir'], 'java'):
            raise ValueError('Missing/finalisation failure: ' + row['rule_id'])
        stamp = json.loads((root / 'database_build.json').read_text(encoding='utf-8'))
        if stamp['source_sha256'] != source_digest(root / task['source_dir']):
            raise ValueError('Source changed since database build: ' + row['rule_id'])
    db = knowledge / 'chroma.sqlite3'
    with sqlite3.connect(db.resolve().as_uri() + '?mode=ro', uri=True) as c:
        counts = dict(c.execute('SELECT c.name,count(e.id) FROM collections c LEFT JOIN segments s ON s.collection=c.id AND s.scope=? LEFT JOIN embeddings e ON e.segment_id=s.id GROUP BY c.name', ('METADATA',)).fetchall())
        missing = [name for name in COLLECTIONS if not counts.get(name)]
        if missing:
            raise ValueError('Missing/empty collections: ' + ', '.join(missing))
        java_urls = c.execute('SELECT count(*) FROM embedding_metadata WHERE key=? AND string_value LIKE ?',
                             ('url', 'https://codeql.github.com/codeql-standard-libraries/java/%')).fetchone()[0]
        if not java_urls:
            raise ValueError('No Java standard-library source URLs in knowledge database')
    result = dict(ready_rules=len(rows), blocked_rules=len(report['blocked']), collections=counts, java_urls=java_urls)
    print(json.dumps(result, indent=2))
    return result


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--prepared', type=Path, required=True)
    p.add_argument('--knowledge', type=Path, required=True)
    p.add_argument('--allow-partial', action='store_true')
    a = p.parse_args()
    check(a.prepared, a.knowledge, a.allow_partial)
