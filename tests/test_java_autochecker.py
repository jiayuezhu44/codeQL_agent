import asyncio
import json
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
sys.path.insert(0, str(ROOT/'src/agent_backends'))
import codex_prompt_my6 as prompts
import ast_extraction
import java_autochecker
from java_autochecker import run_task_evaluation

class JavaTests(unittest.TestCase):
    def test_prompts_both_languages(self):
        for language in ('java', 'python'):
            task = dict(rule_id='test', description='Detect a violation', language=language, working_dir='.')
            for mode in ('atomic', 'whole'):
                phase2 = getattr(prompts, 'phase2_with_rag_'+mode)(task, include_metaops=False)
                phase3 = getattr(prompts, 'phase3_with_rag_'+mode)(task, include_metaops=False, use_codeql_mcp=True, include_dataflow_skeleton=True)
                retry = getattr(prompts, 'refinement_with_rag_'+mode)(task, 'feedback', 2, include_metaops=False, use_codeql_mcp=True)
                self.assertIn('MetaOp knowledge is excluded', phase2)
                self.assertIn('codeql', phase3)
                self.assertIn('feedback', retry)
                if language == 'java':
                    for text in (phase2, phase3, retry):
                        self.assertNotIn('import python', text)
                        self.assertNotIn('getANamedArg', text)
                        self.assertNotIn('requests.get', text)

    def test_java_ast_persistent_cache_reuses_and_invalidates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            task_root = root / 'prepared' / 'rule'
            case = dict(case_id='case-1', database_dir='database', source_dir='source', label=1)
            database = task_root / case['database_dir']
            (database / 'db-java').mkdir(parents=True)
            (database / 'codeql-database.yml').write_text('creationMetadata:\n  cliVersion: 2.27.2\n', encoding='utf-8')
            (database / 'baseline-info.json').write_text('{}', encoding='utf-8')
            (database / 'src.zip').write_bytes(b'source archive')
            source = task_root / case['source_dir']
            source.mkdir(parents=True)
            source_file = source / 'Example.java'
            source_file.write_text('class Example {}', encoding='utf-8')
            task = SimpleNamespace(task_root=str(task_root), cases=[case])
            cache = root / 'ast-cache'
            agent = SimpleNamespace(logger=SimpleNamespace(info=lambda *a: None, warning=lambda *a: None))
            codeql_csv = ('element,node_type,file_path,start_line,end_line,start_column,end_column\n'
                          'node,Element,Example.java,1,1,1,2\n')
            calls = []

            async def query(*args):
                calls.append(args)
                return codeql_csv

            async def version(_path):
                return 'CodeQL CLI 2.27.2'

            with patch.dict('os.environ', {'PI_AST_CACHE_DIR': str(cache)}), \
                 patch.object(ast_extraction, 'run_codeql_query_with_bqrs', query), \
                 patch.object(java_autochecker, '_codeql_version', version):
                first = asyncio.run(java_autochecker.extract_ast(agent, task, str(root / 'run-1')))
                second = asyncio.run(java_autochecker.extract_ast(agent, task, str(root / 'run-2')))
                self.assertTrue(first['success'], first)
                self.assertTrue(second['success'], second)
                self.assertEqual(len(calls), 1)
                self.assertEqual(Path(second['output_files']['ast_csv']).read_text(encoding='utf-8'),
                                 Path(first['output_files']['ast_csv']).read_text(encoding='utf-8'))

                source_file.write_text('class Example { int changed; }', encoding='utf-8')
                third = asyncio.run(java_autochecker.extract_ast(agent, task, str(root / 'run-3')))
                self.assertTrue(third['success'], third)
                self.assertEqual(len(calls), 2)

    def test_multi_database_and_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            cases = [dict(case_id=str(i), database_dir=str(i), annotations_file='annotations', source_dir=str(i), label=label) for i,label in enumerate((1,0,1))]
            task = SimpleNamespace(cases=cases, task_root=tmp)
            Path(tmp, 'annotations').write_text(json.dumps({'samples': [
                dict(sample_id='positive', label=1, file_path='Positive.java', anchor_line=1),
                dict(sample_id='negative', label=0, file_path='Negative.java', anchor_line=2),
            ]}), encoding='utf-8')
            calls = []
            async def runner(**kwargs):
                calls.append(kwargs)
                if kwargs['database_path'].endswith('2'):
                    return 'failed', {}, False
                return 'ok', dict(num_results=1), True
            feedback, result, success = asyncio.run(run_task_evaluation(task, runner, query_path='same.ql', output_dir=tmp, iteration_number=1))
            self.assertFalse(success)
            self.assertEqual((result['tp'],result['fp'],result['fn']), (1,1,0))
            self.assertEqual(result['failed_cases'], ['2'])
            self.assertEqual({c['query_path'] for c in calls}, {'same.ql'})
            self.assertEqual(len({c['output_dir'] for c in calls}), 3)
            self.assertEqual(result['hit_negative_samples'][0]['sample_id'], 'negative')
            self.assertNotIn('"cases"', feedback)

if __name__ == '__main__':
    unittest.main()
