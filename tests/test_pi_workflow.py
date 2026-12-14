"""Exercise Pi -> workflow artifact/metrics -> existing evaluation boundary."""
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


class PiWorkflowTest(unittest.TestCase):
    def test_generated_query_reaches_evaluation(self):
        with tempfile.TemporaryDirectory() as directory:
            runner = Path(directory, "fake.py")
            runner.write_text('''import json,sys,pathlib
r=json.load(sys.stdin)
pathlib.Path(r['cwd'], 'example-query-iter-1.ql').write_text('select 1')
print(json.dumps({'type':'result','success':True,'text':'Query written'}))
''')
            real_spawn = asyncio.create_subprocess_exec

            async def spawn(*args, **kwargs):
                return await real_spawn(sys.executable, str(runner), **kwargs)

            agent = QLAgentIterative(agent_type="pi", model="test", ablation_mode="no_rag",
                                     use_codeql_compile_mcp=False)
            task = SimpleNamespace(rule_id="example", database_path=directory,
                                   annotations_path=str(Path(directory, "annotations.json")))
            agent.backend.setup_workspace(directory, task)

            async def run():
                result = await agent._execute_single_context_window(None, "generate", directory, task, 3, "phase3_iter_1")
                return await agent._test_iteration_query(result, task, directory, 1)

            with patch("agent_backends.pi_backend.asyncio.create_subprocess_exec", spawn), \
                 patch("ql_agent.compile_query_once", new=AsyncMock(return_value="COMPILATION SUCCESS")) as compile_query, \
                 patch("java_autochecker.run_task_evaluation", new=AsyncMock(return_value=("evaluated", {"num_results": 1}, True))) as evaluate:
                result = asyncio.run(run())
            self.assertTrue(result.success)
            compile_query.assert_awaited_once()
            evaluate.assert_awaited_once()
            self.assertEqual(Path(result.query_path).name, "example-query-iter-1.ql")
            metrics = json.loads(Path(directory, "phase3_iter_1_metrics.json").read_text())
            self.assertTrue(metrics["success"])
            self.assertEqual(Path(directory, "phase3_iter_1_output.txt").read_text(), "Query written")


if __name__ == "__main__":
    unittest.main()
