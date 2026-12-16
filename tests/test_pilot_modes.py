import asyncio
import json
import logging
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))
from agent_backends.codex_backend import CodexBackend
from scripts.run_pilot_experiments import MODES
from scripts.chroma_readonly_mcp import _CallLimiter, create_server
from ql_agent import QLAgentIterative


class PilotModesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.task = {"rule_id": "test", "description": "Detect eval",
                     "working_dir": self.tmp.name}

    def backend(self, mode):
        return CodexBackend("gpt-5", logging.getLogger("test"), mode)

    def test_modes_and_refinement(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                backend = self.backend(mode)
                prompts = [backend.create_phase1_prompt(self.task),
                           backend.create_phase3_initial_prompt(self.task, False, "", phase1_output="plan"),
                           backend.create_refinement_prompt(self.task, "feedback", 2, "", phase1_output="plan",
                                                            enable_catalog_rematch=True)]
                if mode.endswith("_mcp"):
                    self.assertEqual(backend._prompt_mode(),
                                     "rag_whole" if mode.startswith("rag_whole") else "rag_atomic")
                    for prompt in prompts[1:]:
                        self.assertIn("codeql_diagnostics", prompt)
                        self.assertIn("file:///", prompt)
                        self.assertNotIn("do not use codeql lsp", prompt.lower())
                for prompt in prompts:
                    self.assertNotIn("{knowledge_kind}", prompt)
                if "_no_metaop" in mode:
                    for prompt in prompts:
                        for forbidden in ("Matched MetaOp", "Use existing exact MetaOp",
                                          "codeql_python_metaops"):
                            self.assertNotIn(forbidden, prompt)
                    if "atomic" in mode:
                        self.assertIn('"kind": "ql"', prompts[0])
                        self.assertIn('"kind": "ql"', prompts[2])
                elif mode.startswith("rag_atomic"):
                    self.assertIn("codeql_ql_metaop_catalog", prompts[0])
                    self.assertIn("codeql_ql_metaop_catalog", prompts[2])
                elif mode.startswith("rag_whole"):
                    self.assertIn("codeql_python_metaops", prompts[0])
                elif mode == "no_rag_no_feedback":
                    self.assertNotIn("## Feedback", prompts[2])
                    self.assertNotIn("actual feedback", prompts[2])
                    self.assertNotIn("Phase 2 AST Results", prompts[1])

    def test_settings_do_not_write_global_config(self):
        for mode in MODES:
            backend = self.backend(mode)
            with patch("builtins.open", side_effect=AssertionError("unexpected file write")):
                backend.setup_workspace(self.tmp.name, self.task)
            overrides = {backend.config_args[i].split("=", 1)[0]:
                         tomllib.loads(backend.config_args[i])[backend.config_args[i].split("=", 1)[0]]
                         for i in range(1, len(backend.config_args), 2)}
            servers = overrides["mcp_servers"]
            if mode.endswith("_mcp"):
                self.assertIn("codeql", servers)
                self.assertIn("CODEQL_PATH", servers["codeql"]["env"])
            else:
                self.assertNotIn("codeql", servers)
            if mode in ("no_rag", "no_rag_no_feedback"):
                self.assertEqual({}, servers)
            elif "_no_metaop" in mode:
                self.assertNotIn("codeql_python_metaops", servers["chroma"]["args"])
                if mode.startswith("rag_atomic"):
                    self.assertIn("codeql_ql_metaop_catalog", servers["chroma"]["args"])
                else:
                    self.assertNotIn("codeql_ql_metaop_catalog", servers["chroma"]["args"])

    def test_failed_phase1_never_runs_ast(self):
        agent = QLAgentIterative(agent_type="codex", model="gpt-5", ablation_mode="no_rag")
        with patch.object(agent, "_execute_single_context_window", new=AsyncMock(return_value={"success": False})), \
             patch("ql_agent.run_phase2", new=AsyncMock()) as ast:
            with self.assertRaisesRegex(RuntimeError, "Phase 1 failed"):
                asyncio.run(agent._run_setup_phases(self.task, None, self.tmp.name, False, ""))
            ast.assert_not_awaited()

    def test_runner_defaults_to_first_row_only(self):
        result = subprocess.run([sys.executable, str(ROOT / "scripts/run_pilot_experiments.py"), "--dry-run"],
                                capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout.count("--task "), 10)
        self.assertEqual(result.stdout.count("--max-iteration 5"), 10)
        self.assertNotIn("sqlalchemy-sql-injection", result.stdout)
        self.assertIn("Example 1: eval-detected", result.stdout)


class ReadOnlyMCPTest(unittest.IsolatedAsyncioTestCase):
    def test_chroma_call_limit_is_shared_across_tools(self):
        limiter = _CallLimiter(2)
        limiter.consume("chroma_get_documents")
        limiter.consume("chroma_query_documents")
        with self.assertRaisesRegex(RuntimeError, r"call limit reached \(2\)"):
            limiter.consume("chroma_get_documents")

    async def test_directory_marker_is_not_compiled_as_a_query(self):
        agent = QLAgentIterative(agent_type="codex", model="gpt-5.6-luna", ablation_mode="no_rag")
        with tempfile.TemporaryDirectory() as directory:
            task = SimpleNamespace(rule_id="example")
            context = {"success": True, "output": "QUERY_FILE_PATH: ./"}
            with patch("ql_agent.compile_query_once", new=AsyncMock()) as compile_query:
                result = await agent._test_iteration_query(context, task, directory, 2)
            self.assertIn("Query file not found", result.error)
            compile_query.assert_not_awaited()

    async def test_unicode_model_output_is_saved_as_utf8(self):
        agent = QLAgentIterative(agent_type="codex", model="gpt-5.6-luna", ablation_mode="no_rag")
        content = "Unicode feedback: \u2022 \ufffd \U0001f600"
        with tempfile.TemporaryDirectory() as directory:
            task = SimpleNamespace(database_path=directory)
            response = {"stdout": content, "stderr": content, "returncode": 0, "api_usage": {}}
            with patch.object(agent.backend, "execute_prompt", new=AsyncMock(return_value=response)):
                result = await agent._execute_single_context_window(None, content, directory, task, 1, "phase1")
            self.assertTrue(result["success"])
            for suffix in ("prompt", "output", "stderr"):
                self.assertEqual((Path(directory) / f"phase1_{suffix}.txt").read_text(encoding="utf-8"), content)

    async def test_deny_metaop_and_mixed_catalog_before_database_access(self):
        class Client:
            def get_collection(self, name):
                raise AssertionError("Denied requests must not access Chroma")
        server = create_server(Client(), ["codeql_local_queries"])
        names = {tool.name for tool in await server.list_tools()}
        self.assertEqual(names, {
            "chroma_query_documents", "chroma_get_documents",
            "chroma_get_catalog_page", "chroma_resolve_catalog_entries",
        })
        for forbidden in ("codeql_python_metaops", "codeql_ql_metaop_catalog"):
            with self.assertRaisesRegex(Exception, "not enabled"):
                await server.call_tool("chroma_get_documents", {"collection_name": forbidden})
            with self.assertRaisesRegex(Exception, "not enabled"):
                await server.call_tool("chroma_get_catalog_page", {"collection_name": forbidden})
        with self.assertRaisesRegex(Exception, "between 1 and 80"):
            await server.call_tool("chroma_get_catalog_page", {
                "collection_name": "codeql_local_queries", "limit": 100,
            })

        full_server = create_server(
            Client(), ["codeql_local_queries"], catalog_mode="full")
        full_names = {tool.name for tool in await full_server.list_tools()}
        self.assertEqual(full_names, {
            "chroma_query_documents", "chroma_get_documents",
            "chroma_get_catalog_page_full",
        })


if __name__ == "__main__":
    unittest.main()
