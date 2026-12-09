"""Offline tests: no model, network, or CodeQL execution."""
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'src')]
from prepare_semgrep_java import extract, within
from semgrep_java_runtime import labeled_sources
from evaluation import RuleQueryEvaluator
from summarize_semgrep_java import summarize
from prepare_semgrep_java_provider import export_provider
import tomllib
from run_semgrep_java_isolated import copy_task_for_execution


def code(*lines):
    return chr(10).join(lines).encode()


class AdapterTests(unittest.TestCase):
    def test_database_copy_writes_do_not_change_seed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            original = root/'original'
            (original/'database/log').mkdir(parents=True)
            (original/'database/log/seed.txt').write_text('unchanged')
            (original/'source').mkdir()
            (original/'annotations.json').write_text('{}')
            (original/'task.json').write_text(json.dumps(dict(language='java', source_dir='source',
                database_dir='database', annotations_file='annotations.json')))
            private = copy_task_for_execution(original/'task.json',root/'private')
            (private.parent/'database/log/seed.txt').write_text('query wrote here')
            (private.parent/'database/cache').mkdir()
            (private.parent/'database/cache/.lock').write_text('lock')
            self.assertEqual((original/'database/log/seed.txt').read_text(),'unchanged')
            self.assertFalse((original/'database/cache').exists())

    def test_provider_export_uses_defined_route_without_embedded_credentials(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root/'input.toml'
            source.write_text(chr(10).join(['model_provider="OpenAI"','[model_providers.OpenAI]',
                                           'name="Test"','base_url="https://example.invalid/v1"',
                                           'wire_api="responses"','experimental_bearer_token="fake-secret"']))
            export_provider(source, root/'exported')
            text = (root/'exported/config.toml').read_text()
            data = tomllib.loads(text)
            self.assertEqual(data['model_provider'], 'experiment_key')
            self.assertEqual(data['model_providers']['experiment_key']['env_key'], 'MY_API_KEY')
            self.assertNotIn('fake-secret', text)

    def test_multiline_and_comment_cleanup(self):
        source = code('class T {', ' void f(){', ' // ruleid: r', ' sink(',
                      '   "literal // ok: r");', ' // ok: r', ' safe();', ' }', '}')
        clean, labels = extract(source, 'r', 'T.java')
        self.assertEqual([(x['start_line'], x['end_line'], x['label']) for x in labels], [(4, 5, 1), (7, 7, 0)])
        self.assertEqual(clean.count(bytes([10])), source.count(bytes([10])))
        self.assertIn(b'literal // ok: r', clean)
        self.assertNotIn(b'// ruleid:', clean)

    def test_todo_blocks(self):
        with self.assertRaisesRegex(ValueError, 'TODO'):
            extract(code('class T { void f(){','// todoruleid: r','sink();','}}'), 'r', 'T.java')

    def test_overlap_blocks(self):
        with self.assertRaisesRegex(ValueError, 'Overlapping'):
            extract(code('// ruleid: r','class T {','// ruleid: r','int x;','}'), 'r', 'T.java')

    def test_syntax_error_blocks(self):
        with self.assertRaisesRegex(ValueError, 'syntax errors'):
            extract(b'class T { void f( {', 'r', 'T.java')

    def test_other_rule_labels_not_counted(self):
        source = code('class T { void f(){','// ruleid: other','x();','// ruleid: other, r','y();','}}')
        clean, labels = extract(source, 'r', 'T.java')
        self.assertEqual(len(labels), 1)
        self.assertEqual(labels[0]['anchor_line'], 5)
        self.assertNotIn(b'ruleid:', clean)

    def test_path_escape(self):
        with self.assertRaises(ValueError):
            within(Path('/tmp/dataset'), '../outside')

    def test_incomplete_summary_does_not_claim_accuracy(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            modes = ['rag_atomic_mcp', 'rag_atomic_no_metaop_mcp']
            (root/'experiment.json').write_text(json.dumps(dict(modes=modes, rules=['r'])))
            result = summarize(root)
            self.assertIsNone(result['groups'][modes[0]]['sample_accuracy'])
            self.assertEqual(result['groups'][modes[0]]['completed_rules'], 0)
            self.assertEqual(result['paired'][0]['change'], 'incomplete')

    def test_multifile_existing_evaluator(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            samples = []
            for name in ['a/T.java', 'b/T.java']:
                path = root / 'source' / name
                path.parent.mkdir(parents=True, exist_ok=True)
                clean, labels = extract(code('class T { void f(){','// ruleid: r','bad();','// ok: r','good();','}}'), 'r', name)
                path.write_bytes(clean)
                for label in labels:
                    label['sample_id'] = str(len(samples))
                    samples.append(label)
            annotations = root / 'annotations.json'
            annotations.write_text(json.dumps(dict(schema_version=1, rule_id='r', samples=samples)))
            task = SimpleNamespace(source_dir=str(root/'source'), annotations_path=str(annotations), rule_id='r')
            self.assertEqual(len(labeled_sources(task)), 2)
            def alert(file, line):
                return dict(locations=[dict(physicalLocation=dict(artifactLocation=dict(uri=file), region=dict(startLine=line)))])
            sarif = root/'results.sarif'
            sarif.write_text(json.dumps(dict(runs=[dict(results=[alert('a/T.java',3), alert('a/T.java',5), alert('b/T.java',1)])])))
            result = RuleQueryEvaluator(str(annotations), 'r').evaluate_sarif_result(str(sarif))
            self.assertEqual([result[k] for k in ('tp','fp','fn','tn','num_unmatched_results')], [1,1,1,1,1])


if __name__ == '__main__':
    unittest.main()
