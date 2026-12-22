import asyncio
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
sys.path.insert(0, str(ROOT/'src/agent_backends'))
import codex_prompt_my6 as prompts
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
