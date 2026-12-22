import json
import logging
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from agent_backends.pi_backend import PiBackend
from agent_backends.pi_compaction import feedback_blocks, compaction_mode, select_feedback_history


class CompactionTest(unittest.TestCase):
    def test_feedback_rounds_are_atomic_and_latest_is_pinned(self):
        tp = 'ROUND1\n**Successfully targeted positive samples:**\n   - ' + 't' * 300 + '\nEND1'
        fn = 'ROUND3\n**Missed positive samples (focus on these):**\n   - ' + 'n' * 300 + '\nEND3'
        middle = 'ROUND2\nmiddle round\nEND2'
        latest = 'ROUND4\nlatest compilation error\nEND4'
        prompt, report = select_feedback_history([tp, middle, fn, latest], lambda xs: 'TASK\n' + '\n'.join(xs),
            trigger_tokens=100, target_chars=500, target_tokens=150)
        self.assertEqual(report['removed_rounds'], [1])
        self.assertIn(fn, prompt)
        self.assertIn(latest, prompt)
        self.assertNotIn('ROUND1', prompt)
        self.assertNotIn('END1', prompt)
        self.assertTrue(report['satisfied'])

    def test_no_feedback_pruning_below_trigger(self):
        original = ['round1', 'round2']
        prompt, report = select_feedback_history(original, lambda xs: '\n'.join(xs))
        self.assertEqual(prompt, '\n'.join(original))
        self.assertFalse(report['triggered'])

    def test_cannot_drop_latest_or_task_to_force_target(self):
        prompt, report = select_feedback_history(['older', 'latest' * 100], lambda xs: 'TASK' + ''.join(xs),
            trigger_tokens=10, target_chars=100, target_tokens=100)
        self.assertFalse(report['satisfied'])
        self.assertIn('latest' * 100, prompt)
        self.assertTrue(prompt.startswith('TASK'))

    def test_exact_feedback_sections_only(self):
        feedback = '**Missed positive samples (focus on these):**\n   - {"id": "a"}\n\n**Other:**\nDo not remove'
        blocks = feedback_blocks(feedback)
        self.assertEqual([b['outcome'] for b in blocks], ['FN'])
        self.assertNotIn('Other', blocks[0]['text'])
        self.assertEqual(feedback_blocks('ordinary tool text says FN FP TP'), [])

    def test_config_validation(self):
        self.assertEqual(compaction_mode({}), 'off')
        for mode in ('native', 'priority', 'layered'):
            self.assertEqual(compaction_mode({'PI_COMPACTION_MODE': mode}), mode)
        with self.assertRaises(ValueError):
            compaction_mode({'PI_COMPACTION_MODE': 'typo'})

    def test_summary_usage_is_counted_once(self):
        rows = [{'type': 'compaction_usage', 'usage': {'input': 12, 'output': 3, 'cost': {'total': 0.1}}},
                {'type': 'compaction_completed', 'usage': {'input': 12}},
                {'type': 'message_end', 'message': {'role': 'assistant', 'usage': {'input': 20, 'output': 4}}}]
        result = PiBackend.parse_usage('\n'.join(map(json.dumps, rows)))
        self.assertEqual(result['total_input_tokens'], 32)
        self.assertEqual(result['total_output_tokens'], 7)
        self.assertEqual(result['total_cost_usd'], 0.1)


if __name__ == '__main__':
    unittest.main()
