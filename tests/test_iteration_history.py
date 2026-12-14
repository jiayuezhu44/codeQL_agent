import asyncio
import json
import re
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from iteration_history import extract_initial_plan, extract_iteration_plan
from data_types import IterationResult
from ql_agent import QLAgentIterative
from agent_backends import ABLATION_MODES
from agent_backends.prompt_helpers_my6 import iteration_plan_output_format


class IterationHistoryTests(unittest.TestCase):
    def test_all_modes_have_explicit_consecutive_steps(self):
        for mode in ABLATION_MODES:
            with self.subTest(mode=mode):
                backend = QLAgentIterative(agent_type="codex", ablation_mode=mode).backend
                task = {"rule_id": "example", "working_dir": "."}
                initial = backend.create_phase3_initial_prompt(task, False, "", phase2_output="plan")
                retry = backend.create_refinement_prompt(task, "feedback", 2, "", history_context="history")
                initial_count = 2 if backend._prompt_mode() == "no_rag" else 5
                retry_count = (2 if mode == "no_rag_no_feedback" else
                               4 if backend._prompt_mode() == "no_rag" else 5)
                for text, count in ((initial, initial_count), (retry, retry_count)):
                    numbers = [int(n) for n in re.findall(r"(?m)^### Step (\d+):", text)]
                    self.assertEqual(numbers, list(range(1, count + 1)))
                    if backend._prompt_mode() != "no_rag":
                        qll = text.index("Supplement QLL only for unresolved")
                        self.assertLess(text.index("### Step 3:"), qll)
                        self.assertLess(qll, text.index("### Step 4:"))
                if backend._prompt_mode() != "no_rag":
                    self.assertNotIn("Catalog Rematch", retry)
                    self.assertIn("### Step 4: Implement and Verify", retry)

    def test_initial_and_retry_share_plan_format_in_all_modes(self):
        for mode in ABLATION_MODES:
            with self.subTest(mode=mode):
                backend = QLAgentIterative(agent_type="codex", ablation_mode=mode).backend
                task = {"rule_id": "example", "working_dir": "."}
                prompts = [
                    backend.create_phase3_initial_prompt(task, False, "", phase2_output="plan"),
                    backend.create_refinement_prompt(task, "feedback", 2, "", phase2_output="plan"),
                ]
                for prompt in prompts:
                    self.assertEqual(prompt.count(iteration_plan_output_format()), 1)
                    self.assertEqual(prompt.count("[ITERATION_PLAN]"), 1)
                    self.assertNotIn("[PHASE_2_COMPLETE]", prompt)
                    self.assertTrue(prompt.strip().splitlines()[-1].startswith("QUERY_FILE_PATH:"))

    def test_extracts_final_plan_not_tool_content_or_progress(self):
        events = [
            {"type": "item.completed", "item": {"type": "agent_message", "text": "Searching now"}},
            {"type": "item.completed", "item": {"type": "mcp_tool_call", "result": "[ITERATION_PLAN]wrong[/ITERATION_PLAN]"}},
            {"type": "item.completed", "item": {"type": "agent_message", "text": "### Rule Understanding\nreal plan\n[PHASE_2_COMPLETE]"}},
        ]
        text = "\n".join(json.dumps(e) for e in events)
        self.assertEqual(extract_initial_plan(text), "### Rule Understanding\nreal plan")
        self.assertEqual(extract_iteration_plan(text), "")
        self.assertEqual(extract_iteration_plan(json.dumps(events[1])), "")
        events[-1]["item"]["text"] = "[ITERATION_PLAN]\nrevised\n[/ITERATION_PLAN]\nQUERY_FILE_PATH: x.ql"
        self.assertEqual(extract_iteration_plan("\n".join(json.dumps(e) for e in events)), "revised")

    def test_three_rounds_keep_every_ql_and_inherit_missing_plan(self):
        for mode in ("no_rag", "rag_atomic_mcp", "no_rag_no_feedback"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as directory:
                agent = QLAgentIterative(agent_type="codex", ablation_mode=mode)
                task = SimpleNamespace(rule_id="example", working_dir=directory, max_iteration=3)
                prompts = []
                async def execute(config, prompt, out, task, phase, name):
                    prompts.append(prompt)
                    i = len(prompts)
                    plan = f"[ITERATION_PLAN]plan_v{i}[/ITERATION_PLAN]" if i != 2 else "No plan produced"
                    return {"success": True, "output": plan}
                async def evaluate(result, task, out, iteration):
                    path = Path(out) / f"query_{iteration}.ql"
                    path.write_text(f"// QL_VERSION_{iteration}\nimport python", encoding="utf-8")
                    return IterationResult(iteration_number=iteration, query_path=str(path),
                                           error=f"COMPILE_ERROR_{iteration}")
                with patch.object(agent, "_execute_single_context_window", side_effect=execute), \
                     patch.object(agent, "_test_iteration_query", side_effect=evaluate), \
                     patch.object(agent, "_is_iteration_successful", return_value=False):
                    asyncio.run(agent._run_iterative_phase3(task, None, directory, False, "", phase2_output="INITIAL_PLAN"))
                second_feedback = Path(directory, "feedback_iter_2.txt").read_text(encoding="utf-8")
                self.assertIn("plan_v1", second_feedback)
                self.assertIn("previous plan is retained", second_feedback)
                self.assertEqual(agent.iteration_results[1].plan_status, "inherited")
                self.assertEqual(Path(directory, "plan_iter_3.txt").read_text(), "plan_v3")
                if mode == "no_rag_no_feedback":
                    self.assertNotIn("COMPILE_ERROR_1", prompts[2])
                    self.assertNotIn("COMPILE_ERROR_2", prompts[2])
                    self.assertIn("plan_v1", prompts[2])
                else:
                    for i in (1, 2):
                        self.assertEqual(prompts[2].count(f"QL_VERSION_{i}"), 1)
                        self.assertIn(f"COMPILE_ERROR_{i}", prompts[2])
                    self.assertEqual(prompts[2].count("INITIAL_PLAN"), 1)
                    self.assertEqual(prompts[2].count("### Step 1: Review History"), 1)
                    self.assertNotIn("## Previous Iteration Feedback", prompts[2])

    def test_all_modes_preserve_history_or_feedback_ablation(self):
        for mode in ABLATION_MODES:
            with self.subTest(mode=mode):
                backend = QLAgentIterative(agent_type="codex", ablation_mode=mode).backend
                text = backend.create_refinement_prompt(
                    {"rule_id": "example", "working_dir": "."}, "latest_duplicate", 3, "",
                    phase2_output="plan_duplicate", history_context="HISTORY_SENTINEL")
                if mode == "no_rag_no_feedback":
                    self.assertNotIn("HISTORY_SENTINEL", text)
                else:
                    self.assertEqual(text.count("HISTORY_SENTINEL"), 1)
                    self.assertNotIn("plan_duplicate", text)
                    self.assertNotIn("latest_duplicate", text)
