import asyncio
import logging
from pathlib import Path
import sys
import tempfile
import tomllib
import unittest
from unittest.mock import AsyncMock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from codeql_compile_mcp import CompileTool
from query_subagents_evaluation import CompilationSubagent
from agent_backends import ABLATION_MODES
from agent_backends.codex_backend import CodexBackend


class CompileMCPTests(unittest.IsolatedAsyncioTestCase):
    async def test_registration_keeps_compile_separate_from_lsp(self):
        backend = CodexBackend("test", logging.getLogger(__name__), "no_rag",
                               use_codeql_compile_mcp=True)
        backend.output_dir = str(ROOT)
        backend.experiment_output_root = str(ROOT.parent)
        with patch.object(backend, "_validate_runtime_isolation"), \
             patch.object(backend, "_validate_output_isolation"):
            backend._configure_phase_tools("phase3_iter_1")
        config = tomllib.loads("\n".join(backend.config_args[1::2]))
        self.assertEqual(set(config["mcp_servers"]), {"codeql_compile"})
        self.assertEqual(config["mcp_servers"]["codeql_compile"]["tool_timeout_sec"], 120)
        self.assertIn("deny", config["permissions"]["experiment"]["filesystem"].values())
        with patch.object(backend, "_validate_runtime_isolation"), \
             patch.object(backend, "_validate_output_isolation"):
            backend._configure_phase_tools("phase2")
        config = tomllib.loads("\n".join(backend.config_args[1::2]))
        self.assertEqual(config["mcp_servers"], {})

    async def test_limit_cleanup_summary_and_new_iteration(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "qlpack.yml").write_text("name: test/query\nversion: 0.0.0\n")
            compiler = CompilationSubagent()
            async def compile_candidate(path, timeout_seconds):
                self.assertEqual(timeout_seconds, 90)
                self.assertEqual(Path(path).read_text(), "select 1")
                Path(path).with_suffix(".qlo").write_text("artifact")
                return {"success": False, "stderr": "noise\nERROR: " + "x" * 150}
            compiler.compile_query = AsyncMock(side_effect=compile_candidate)
            tool = CompileTool(root, compiler)
            for remaining in range(4, -1, -1):
                result = await tool.compile("select 1")
                self.assertIn(f"Remaining compile calls: {remaining}/5", result)
                self.assertNotIn("noise", result)
                self.assertIn("ERROR: " + "x" * 150, result)  # Preserve complete diagnostics.
                self.assertEqual(list(root.iterdir()), [root / "qlpack.yml"])
            self.assertIn("LIMIT REACHED", await tool.compile("select 2"))
            self.assertEqual(compiler.compile_query.await_count, 5)
            fresh = CompileTool(root, compiler)
            self.assertIn("4/5", await fresh.compile("select 1"))

    async def test_success_timeout_and_exception_cleanup(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "qlpack.yml").touch()
            compiler = CompilationSubagent()
            compiler.compile_query = AsyncMock(side_effect=[
                {"success": True}, {"success": False, "timed_out": True}, RuntimeError("test")])
            tool = CompileTool(root, compiler)
            self.assertIn("COMPILATION SUCCESS", await tool.compile("select 1"))
            self.assertIn("COMPILATION TIMEOUT", await tool.compile("select 1"))
            with self.assertRaises(RuntimeError):
                await tool.compile("select 1")
            self.assertEqual(tool.calls, 3)
            self.assertEqual(list(root.iterdir()), [root / "qlpack.yml"])

    async def test_real_child_process_is_terminated_on_timeout(self):
        spawn = asyncio.create_subprocess_exec
        children = []
        async def sleeping_process(*args, **kwargs):
            proc = await spawn(sys.executable, "-c", "import time; time.sleep(60)", **kwargs)
            children.append(proc)
            return proc
        compiler = CompilationSubagent()
        # Allow taskkill to use the real subprocess implementation on Windows.
        async def dispatch(*args, **kwargs):
            if args[0] == "taskkill":
                return await spawn(*args, **kwargs)
            return await sleeping_process(*args, **kwargs)
        with patch("query_subagents_evaluation.asyncio.create_subprocess_exec", side_effect=dispatch):
            result = await compiler.compile_query("unused.ql", timeout_seconds=0.1)
        self.assertTrue(result["timed_out"])
        self.assertIsNotNone(children[0].returncode)

    async def test_all_modes_prompt_and_phase_registration(self):
        task = {"rule_id": "example", "working_dir": "."}
        for mode in ABLATION_MODES:
            for enabled in (False, True):
                backend = CodexBackend("test", logging.getLogger(__name__), mode,
                                       use_codeql_compile_mcp=enabled)
                backend.output_dir = str(ROOT)
                for prompt in (
                    backend.create_phase3_initial_prompt(task, False, ""),
                    backend.create_refinement_prompt(task, "feedback", 2, ""),
                ):
                    self.assertEqual("#### Compile the Candidate Query" in prompt, enabled)
                    if enabled:
                        self.assertIn("5 compilation calls", prompt)
                        self.assertIn("90-second timeout", prompt)
                        self.assertNotIn("Do not use Chroma or CodeQL MCP.", prompt)
                with patch.object(backend, "_write_codex_config") as configure:
                    backend._configure_phase_tools("phase2")
                    if enabled:
                        self.assertFalse(configure.call_args.kwargs["include_compile"])
                    else:
                        configure.assert_not_called()
                    backend._configure_phase_tools("phase3_iter_2")
                    if enabled:
                        self.assertTrue(configure.call_args.kwargs["include_compile"])


if __name__ == "__main__":
    unittest.main()
