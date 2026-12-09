"""Download the full Semgrep java directory, then sample Java rules."""
import argparse
import hashlib
import io
import json
import random
import re
import time
import zipfile
from pathlib import Path, PurePosixPath
from urllib.request import Request, urlopen

import yaml


def fetch(url):
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers={'User-Agent': 'semgrep-java-dataset/1.0'}), timeout=120) as response:
                return response.read()
        except OSError:
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--count', type=int, default=30)
    parser.add_argument('--seed', type=int, default=20261129)
    parser.add_argument('--commit', help='Optional full commit SHA; otherwise resolve develop')
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Output already exists; choose a new directory to avoid overwriting')
    if args.count < 1:
        parser.error('count must be positive')
    commit = args.commit or json.loads(fetch('https://api.github.com/repos/semgrep/semgrep-rules/commits/develop'))['sha']
    if not re.fullmatch('[0-9a-fA-F]{40}', commit):
        parser.error('Expected a full 40-character commit SHA')
    print('Downloading develop snapshot:', commit, flush=True)
    archive = zipfile.ZipFile(io.BytesIO(fetch(f'https://codeload.github.com/semgrep/semgrep-rules/zip/{commit}')))
    files = {}
    for entry in archive.infolist():
        parts = PurePosixPath(entry.filename).parts
        if entry.is_dir() or len(parts) < 3 or parts[1] != 'java':
            continue
        if any(p in ('.', '..') or ':' in p or '\\' in p for p in parts):
            raise ValueError('Unsafe archive path: ' + entry.filename)
        files['/'.join(parts[1:])] = archive.read(entry)
    candidates = []
    for path in sorted(files):
        if PurePosixPath(path).suffix not in ('.yaml', '.yml'):
            continue
        doc = yaml.safe_load(files[path].decode('utf-8'))
        if not isinstance(doc, dict):
            continue
        for rule in doc.get('rules', []):
            if 'java' not in rule.get('languages', []):
                continue
            stem = str(PurePosixPath(path).with_suffix(''))
            tests = sorted(p for p in files if p.endswith('.java') and (p == stem + '.java' or p.startswith(stem + '.')))
            candidates.append(dict(rule_id=rule['id'], rule_file=path, test_files=tests, mode=rule.get('mode', 'search')))
    candidates.sort(key=lambda r: (r['rule_file'], r['rule_id']))
    if len(candidates) < args.count:
        raise ValueError(f'Only {len(candidates)} Java rules; requested {args.count}')
    selected = random.Random(args.seed).sample(candidates, args.count)
    args.output.mkdir(parents=True)
    for path, content in files.items():
        dest = args.output / 'all' / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(content)
    for record in selected:
        record['files'] = []
        for path in [record['rule_file'], *record['test_files']]:
            dest = args.output / 'selected' / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(files[path])
            record['files'].append(dict(path=path, sha256=hashlib.sha256(files[path]).hexdigest(), url=f'https://github.com/semgrep/semgrep-rules/blob/{commit}/{path}'))
    manifest = dict(repository='https://github.com/semgrep/semgrep-rules', commit=commit, seed=args.seed, java_file_count=len(files), candidate_count=len(candidates), selected_count=len(selected), selection_scope='All rules declaring java under java/; no test-quality filtering', records=selected)
    for name, data in [('selection.json', manifest), ('candidates.json', candidates)]:
        (args.output / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'Saved {len(files)} Java-directory files; sampled {len(selected)} of {len(candidates)} rules.')
    print('Manifest:', args.output / 'selection.json')


if __name__ == '__main__':
    main()
