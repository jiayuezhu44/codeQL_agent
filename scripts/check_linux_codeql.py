"""Check Linux runtime and an existing database without calling a model."""
import os
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
cli = os.environ.get('CODEQL_PATH', str(root / 'codeql_runtime/codeql/codeql'))
database = root / 'datasets/ha_selected_30/prepared/pyramid-authtkt-cookie-samesite/database'
subprocess.run([cli, 'version'], check=True)
with tempfile.TemporaryDirectory(prefix='codeql_linux_check_') as folder:
    work = Path(folder)
    (work / 'qlpack.yml').write_text('name: local/linux-check\nversion: 0.0.0\ndependencies:\n  codeql/python-all: "*"\n')
    query = work / 'check.ql'
    query.write_text('import python\nfrom Call c select c, c.toString()\n')
    bqrs = work / 'check.bqrs'
    subprocess.run([cli, 'query', 'run', str(query), '--database', str(database),
                    '--search-path', str(root / 'codeql_runtime/codeql'),
                    '--output', str(bqrs)], check=True)
    subprocess.run([cli, 'bqrs', 'decode', str(bqrs), '--format=csv'], check=True)
print('PASS: Linux CodeQL queried the existing database; no model calls.')
