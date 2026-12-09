import importlib.util,json,tempfile
from pathlib import Path
spec=importlib.util.spec_from_file_location('builder','codeQL_agent/scripts/build_codeql_dbs.py')
b=importlib.util.module_from_spec(spec);spec.loader.exec_module(b)
with tempfile.TemporaryDirectory() as tmp:
 for language,ext in [('python','py'),('java','java')]:
  root=Path(tmp)/language; (root/'source').mkdir(parents=True)
  (root/'source'/('Fixture.'+ext)).write_text('class Example {}' if language=='java' else 'x=1')
  task=root/'task.json';task.write_text(json.dumps(dict(schema_version=1,language=language,rule_id='example',source_dir='source',database_dir='database')))
  status,command=b.process_task(task,'codeql',dry_run=True)
  assert status=='dry_run' and '--language '+language in command,(status,command)
  db=root/'database';(db/('db-'+language)).mkdir(parents=True)
  (db/'codeql-database.yml').write_text('finalised: true\n')
  (root/'database_build.json').write_text(json.dumps(dict(source_sha256=b.source_digest(root/'source'))))
  assert b.process_task(task,'codeql',dry_run=True)[0]=='skipped'
  (root/'source'/('Fixture.'+ext)).write_text('changed')
  assert b.process_task(task,'codeql',dry_run=True)[0]=='failed'
print('PASS: Python/Java command generation, finalised database reuse, changed-source rejection')
