"""Offline regression tests for cost accounting and paired comparisons."""
import json
from pathlib import Path
import tempfile
import unittest
import asyncio
from types import SimpleNamespace

from common import Journal, parse_codex_usage, save
from run import recover_autochecker_stream_error
from summarize import summarize
from worker import instrument_agent


class MeasurementTests(unittest.TestCase):
    def test_reuses_saved_recovery_when_resumed_stream_has_no_augment_marker(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            stable = out / 'candidate_067.ql'
            working = out / 'native_continuation_31_45' / 'task' / 'task.ql'
            stable.write_text('stable', encoding='utf-8')
            working.parent.mkdir(parents=True)
            working.write_text('working', encoding='utf-8')
            (out / 'console.log').write_text('LLM request started\n', encoding='utf-8')
            save(out / 'result.json', dict(
                error='APIError: Upstream response stream was interrupted'))
            save(out / 'resume_recovery.json', dict(
                case_name='sample.py', completed_rounds=10, next_round=11,
                full_rounds=15, stable_checker=str(stable), working_checker=str(working)))

            resumed = recover_autochecker_stream_error(
                dict(continue_after=30), out, max_rounds=45)

            self.assertEqual(resumed['continue_after'], 40)
            self.assertEqual(resumed['resume_case_name'], 'sample.py')
            self.assertEqual(resumed['resume_working_checker'],
                             '/results/native_continuation_31_45/task/task.ql')

    def test_reuses_saved_recovery_when_stable_checker_already_passes_case(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            stable = out / 'candidate_067.ql'
            working = out / 'native_continuation_31_45' / 'task' / 'task.ql'
            stable.write_text('stable', encoding='utf-8')
            working.parent.mkdir(parents=True)
            working.write_text('working', encoding='utf-8')
            save(out / 'result.json', dict(
                error="RuntimeError: Recovery case 'sample.py' is not failed by the stable Checker"))
            save(out / 'resume_recovery.json', dict(
                case_name='sample.py', completed_rounds=10, next_round=11,
                full_rounds=15, stable_checker=str(stable), working_checker=str(working)))

            resumed = recover_autochecker_stream_error(
                dict(continue_after=30), out, max_rounds=45)

            self.assertEqual(resumed['continue_after'], 40)
            self.assertEqual(resumed['resume_next_round'], 11)
            self.assertEqual(resumed['resume_stable_checker'], '/results/candidate_067.ql')

    def test_failed_backend_is_not_reported_as_complete_cost(self):
        async def execute(*args):
            return dict(returncode=1, stdout=json.dumps(dict(type='turn.completed',
                        usage=dict(input_tokens=100, output_tokens=20))))

        async def test(*args):
            return SimpleNamespace(query_path=None, compilation_successful=False, error='compile failed')

        with tempfile.TemporaryDirectory() as directory:
            journal = Journal(directory, 'task', 'ours', 15, 'outer_attempt')
            agent = SimpleNamespace(backend=SimpleNamespace(execute_prompt=execute),
                                    _test_iteration_query=test, _is_iteration_successful=lambda r: False)
            instrument_agent(agent, journal)
            asyncio.run(agent.backend.execute_prompt('', {}, '', 'phase2'))
            result = journal.finish(error='backend failed')
            self.assertEqual(result['observed_total_tokens'], 120)
            self.assertIsNone(result['total_tokens'])

    def test_agent_candidate_uses_native_success_criterion(self):
        async def execute(*args):
            return dict(returncode=0, stdout=json.dumps(dict(type='turn.completed',
                        usage=dict(input_tokens=50, output_tokens=10))))

        async def test(*args):
            return SimpleNamespace(query_path='query.ql', compilation_successful=True, error=None,
                                   semantic_success=args[-1] == 2)

        with tempfile.TemporaryDirectory() as directory:
            journal = Journal(directory, 'task', 'ours', 15, 'outer_attempt')
            agent = SimpleNamespace(backend=SimpleNamespace(execute_prompt=execute),
                _test_iteration_query=test, _is_iteration_successful=lambda r: r.semantic_success)
            instrument_agent(agent, journal)
            for attempt in (1, 2):
                asyncio.run(agent.backend.execute_prompt('', {}, '', 'phase3'))
                asyncio.run(agent._test_iteration_query({}, None, '', attempt))
            result = journal.finish()
            self.assertEqual(result['first_success']['attempt'], 2)
            self.assertEqual(result['first_success']['total_tokens'], 120)

    def test_modern_usage_does_not_double_count_subsets_or_legacy(self):
        events = [dict(type='turn.completed', usage=dict(input_tokens=100, output_tokens=20,
                   cached_input_tokens=80, reasoning_output_tokens=10)),
                  dict(msg=dict(type='token_count', input_tokens=100, output_tokens=20))]
        usage = parse_codex_usage('\n'.join(map(json.dumps, events)))
        self.assertEqual(usage['total_tokens'], 120)
        self.assertTrue(usage['usage_complete'])

    def test_cumulative_legacy_uses_last_frame(self):
        events = [dict(msg=dict(type='token_count', info=dict(total_token_usage=dict(
            input_tokens=n, output_tokens=n // 10)))) for n in (100, 200)]
        self.assertEqual(parse_codex_usage('\n'.join(map(json.dumps, events)))['total_tokens'], 220)

    def test_unknown_usage_is_not_zero_cost(self):
        with tempfile.TemporaryDirectory() as directory:
            journal = Journal(directory, 'task', 'ours', 15, 'outer_attempt')
            journal.usage('phase2', parse_codex_usage('no token frames'))
            journal.candidate(1, True)
            result = journal.finish()
            self.assertIsNone(result['first_success']['total_tokens'])
            self.assertFalse(result['usage_complete'])

    def test_first_success_excludes_later_cost(self):
        with tempfile.TemporaryDirectory() as directory:
            journal = Journal(directory, 'task', 'ours', 15, 'outer_attempt')
            usage = parse_codex_usage(json.dumps(dict(type='turn.completed', usage=dict(input_tokens=100, output_tokens=20))))
            journal.usage('planning', usage)
            journal.usage('phase3', usage)
            journal.candidate(1, False)
            journal.usage('retry', usage)
            journal.candidate(2, True)
            journal.usage('unexpected_later_call', usage)
            self.assertEqual(journal.finish()['first_success']['total_tokens'], 360)

    def test_paired_tasks_are_intersection_not_separate_success_sets(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            tasks = [dict(dataset='java', method=m, task_id=t) for m in ('a', 'b') for t in ('x', 'y')]
            save(root / 'manifest.json', dict(tasks=tasks, protocol=dict(checkpoints=[5, 10, 15], max_rounds=15)))
            for task in tasks:
                out = root / 'java' / task['method'] / task['task_id']
                journal = Journal(out, task['task_id'], task['method'], 15, 'outer_attempt')
                journal.usage('phase', parse_codex_usage(json.dumps(dict(type='turn.completed', usage=dict(input_tokens=10, output_tokens=5)))))
                journal.candidate(1, task['task_id'] == 'x' or task['method'] == 'a')
                journal.finish()
            result = summarize(root)['java']
            self.assertEqual(result['common_success_tasks'], ['x'])
            self.assertEqual(result['methods']['a']['paired_tasks'], 1)
            self.assertEqual(result['methods']['b']['success'], 1)


if __name__ == '__main__':
    unittest.main()
