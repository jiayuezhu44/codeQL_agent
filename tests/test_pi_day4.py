"""Workflow repair, checkpoint validation, and cancellation without API keys."""
import asyncio
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ql_agent import QLAgentIterative
from workflow_checkpoint import WorkflowCheckpoint
from process_lifecycle import communicate_owned


class Day4Test(unittest.TestCase):
    def task(self, directory):
        return SimpleNamespace(rule_id="example", model="fixture", language="python",
                               description="example", max_iteration=2, output_dir=directory,
                               database_path=directory, source_dir=directory,
                               annotations_path=str(Path(directory, "annotations.json")))

    def test_failed_query_enters_repair_and_saves_boundary(self):
        with tempfile.TemporaryDirectory() as directory:
            agent = QLAgentIterative(agent_type="pi", model="fixture", ablation_mode="no_rag")
            task = self.task(directory)
            prompts = []

            async def execute(prompt, env, cwd, phase):
                prompts.append(prompt)
                iteration = int(phase.rsplit("_", 1)[1])
                Path(cwd, f"example-query-iter-{iteration}.ql").write_text(f"// candidate {iteration}\nselect 1")
                return dict(stdout="[ITERATION_PLAN]plan[/ITERATION_PLAN]", stderr="", returncode=0)

            evaluation = dict(num_results=1, num_positive_samples=1, tp=1, fp=0, fn=0, tn=1,
                              num_unmatched_results=0, num_unlocalizable_results=0)
            with patch.object(agent, "_run_setup_phases", new=AsyncMock(return_value=(
                    {"success": True, "output": ""}, {"success": True, "output": "INITIAL_PLAN"}))), \
                 patch.object(agent.backend, "execute_prompt", side_effect=execute), \
                 patch("ql_agent.compile_query_once", new=AsyncMock(side_effect=[
                     "COMPILATION FAILED: missing predicate", "COMPILATION SUCCESS"])), \
                 patch("java_autochecker.run_task_evaluation", new=AsyncMock(return_value=("evaluated", evaluation, True))):
                result = asyncio.run(agent.run_iterative_analysis(task, use_cache=False))
            self.assertTrue(result["success"], result)
            self.assertEqual(len(prompts), 2)
            self.assertIn("missing predicate", prompts[1])
            checkpoint = json.loads(Path(result["output_dir"], "workflow_checkpoint.json").read_text())
            self.assertEqual(checkpoint["completed_iteration"], 2)
            self.assertEqual(checkpoint["status"], "succeeded")
            self.assertFalse(checkpoint["identity"]["compaction"])

    def test_checkpoint_rejects_other_rule_mode_or_changed_artifact(self):
        with tempfile.TemporaryDirectory() as directory:
            plan = Path(directory, "analysis_plan.txt")
            plan.write_text("original plan")
            checkpoint = WorkflowCheckpoint(directory, {"rule": "A", "mode": "full"})
            checkpoint.boundary(0, 2)
            restored = WorkflowCheckpoint(directory, {"rule": "A", "mode": "full"}, True)
            self.assertEqual(restored.data["run_id"], checkpoint.data["run_id"])
            for identity in ({"rule": "B", "mode": "full"}, {"rule": "A", "mode": "no_rag"}):
                with self.assertRaisesRegex(ValueError, "differs"):
                    WorkflowCheckpoint(directory, identity, True)
            plan.write_text("changed")
            with self.assertRaisesRegex(ValueError, "artifact"):
                WorkflowCheckpoint(directory, checkpoint.data["identity"], True)

    def test_resume_uses_feedback_and_stops_at_original_iteration_budget(self):
        with tempfile.TemporaryDirectory() as directory:
            task = self.task(directory)
            agent = QLAgentIterative(agent_type="pi", model="fixture", ablation_mode="no_rag")
            stopped_directory = None

            async def execute(prompt, env, cwd, phase):
                nonlocal stopped_directory
                stopped_directory = cwd
                if phase.endswith("_2"):
                    return dict(stdout="", stderr="stopped", returncode=1, stop_reason="max_turns")
                Path(cwd, "example-query-iter-1.ql").write_text("select 1")
                return dict(stdout="plan", stderr="", returncode=0)

            with patch.object(agent, "_run_setup_phases", new=AsyncMock(return_value=(
                    {"success": True, "output": ""}, {"success": True, "output": "INITIAL_PLAN"}))), \
                 patch.object(agent.backend, "execute_prompt", side_effect=execute), \
                 patch("ql_agent.compile_query_once", new=AsyncMock(return_value="FIRST_COMPILE_ERROR")):
                first = asyncio.run(agent.run_iterative_analysis(task, False))
            self.assertEqual(first["error"], "max_turns")
            saved = json.loads(Path(stopped_directory, "workflow_checkpoint.json").read_text())
            self.assertEqual(saved["completed_iteration"], 1)
            task.resume_results_dir = stopped_directory
            # A partial artifact must not pass evaluation after the fresh session.
            Path(stopped_directory, "example-query-iter-2.ql").write_text("stale")
            restored = QLAgentIterative(agent_type="pi", model="fixture", ablation_mode="no_rag")
            with patch.object(restored, "_run_setup_phases", new=AsyncMock()) as setup, \
                 patch.object(restored.backend, "execute_prompt", new=AsyncMock(return_value=dict(
                     stdout="No query generated", stderr="", returncode=0))) as repair, \
                 patch("ql_agent.compile_query_once", new=AsyncMock()) as compile_query:
                result = asyncio.run(restored.run_iterative_analysis(task, False))
            setup.assert_not_awaited()
            repair.assert_awaited_once()
            compile_query.assert_not_awaited()
            self.assertIn("FIRST_COMPILE_ERROR", repair.call_args.args[0])
            self.assertIn("Max iterations (2)", result["error"])
            self.assertEqual(result["total_iterations"], 2)
            self.assertFalse(Path(stopped_directory, "example-query-iter-2.ql").exists())
            final = json.loads(Path(stopped_directory, "workflow_checkpoint.json").read_text())
            self.assertEqual(final["completed_iteration"], 2)

    def test_whole_run_timeout_cancels_outer_work_and_saves_status(self):
        with tempfile.TemporaryDirectory() as directory:
            agent = QLAgentIterative(agent_type="pi", model="fixture", ablation_mode="no_rag")
            task = self.task(directory)

            async def stuck(*args):
                await asyncio.sleep(30)

            with patch.dict(os.environ, {"PI_RUN_TIMEOUT_SECONDS": "0.05"}), \
                 patch.object(agent, "_run_setup_phases", side_effect=stuck):
                result = asyncio.run(agent.run_iterative_analysis(task, False))
            self.assertEqual(result["error"], "run_timeout")
            saved = json.loads(Path(result["output_dir"], "workflow_checkpoint.json").read_text())
            self.assertEqual(saved["status"], "run_timeout")
            self.assertFalse(saved["planning_complete"])

    def test_cancelled_evaluation_reaps_real_subprocess(self):
        async def run():
            process = await asyncio.create_subprocess_exec(
                sys.executable, "-c", "import time; time.sleep(30)",
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
                start_new_session=os.name != "nt")
            task = asyncio.create_task(communicate_owned(process))
            await asyncio.sleep(0.05)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
            self.assertIsNotNone(process.returncode)
        asyncio.run(run())


if __name__ == "__main__":
    unittest.main()
