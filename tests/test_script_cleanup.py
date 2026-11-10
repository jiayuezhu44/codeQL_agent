import contextlib
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import build_knowledge_catalog as catalog
from scripts import run_pilot_experiments as runner


class ScriptCleanupTests(unittest.TestCase):
    def test_conversion_preserves_content_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = 'import python\nfrom Name n select n\n'
            raw = root / 'raw.jsonl'
            raw.write_text(json.dumps(dict(meta_op_id='op1', meta_op='Names',
                category='AST', meta_impl=source,
                query_sha256=hashlib.sha256(source.encode()).hexdigest())) + '\n')
            report = root / 'report.json'
            report.write_text('{"records": 1}')
            output = root / 'prepared'
            manifest, _, count = catalog.convert(raw, report, output)
            self.assertEqual(count, 1)
            docs = catalog.prepare_metaops(manifest, 'metaops')
            self.assertEqual(len(docs), 1)
            implementation = output / 'implementations/op1.ql'
            self.assertEqual(implementation.read_text(), source)
            implementation.write_text('human revision')
            with self.assertRaisesRegex(ValueError, 'must be empty'):
                catalog.convert(raw, report, output)
            self.assertEqual(implementation.read_text(), 'human revision')

    def test_batch_layout_and_summary_without_model(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            csv = root / 'tasks.csv'
            csv.write_text('rule_id\none\ntwo\n')
            for name in ('one', 'two'):
                task = root / name / 'task.json'
                task.parent.mkdir()
                task.write_text('{}')
            out = root / 'results'
            def fake_run(command, **kwargs):
                destination = Path(command[command.index('--output-dir') + 1]) / 'run'
                destination.mkdir(parents=True)
                success = destination.parent.parent.name == 'one'
                (destination / 'run_status.json').write_text(json.dumps({'success': success}))
                return SimpleNamespace(returncode=0)
            argv = ['runner', '--csv', str(csv), '--prepared-dir', str(root),
                    '--rows', '1', '2', '--modes', 'no_rag', '--output-dir', str(out)]
            with patch.object(sys, 'argv', argv), patch.object(runner.subprocess, 'run', side_effect=fake_run), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(runner.main(), 1)
            rows = json.loads((out / 'summary.json').read_text())
            self.assertEqual([r['rule_id'] for r in rows], ['one', 'two'])
            for name in ('one', 'two'):
                self.assertTrue((out / name / 'summary.json').is_file())
            argv[argv.index('--rows'):argv.index('--modes')] = ['--all']
            argv += ['--dry-run']
            with patch.object(sys, 'argv', argv), patch.object(runner.subprocess, 'run') as call, contextlib.redirect_stdout(io.StringIO()) as printed:
                self.assertEqual(runner.main(), 0)
                call.assert_not_called()
                self.assertEqual(printed.getvalue().count('--task '), 2)


if __name__ == '__main__':
    unittest.main()
