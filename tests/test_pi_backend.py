"""Pi adapter contract tests without credentials or an installed model runtime."""
import asyncio
import json
import logging
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from agent_backends import create_backend
from agent_backends.pi_backend import PiBackend


class PiBackendTest(unittest.TestCase):
    def backend(self):
        return create_backend("pi", "test-model", logging.getLogger("test"), "no_rag", False)

    def test_unknown_modes_fail_explicitly(self):
        with self.assertRaises(ValueError):
            create_backend("pi", "model", logging.getLogger(), "unknown", False)

    def test_phase_and_mode_service_matrix(self):
        from agent_backends import ABLATION_MODES
        with tempfile.TemporaryDirectory() as directory:
            for mode in ABLATION_MODES:
                backend = PiBackend("test", logging.getLogger(), mode, True)
                backend.setup_workspace(directory, {})
                planning = backend._mcp_servers("phase2", {})
                generation = backend._mcp_servers("phase3_iter_1", {})
                self.assertNotIn("codeql_compile", planning)
                self.assertEqual("codeql_compile" in generation, mode != "no_tools")
                self.assertEqual("chroma" in generation, mode not in
                                 ("no_tools", "no_rag", "no_rag_no_feedback", "no_docs"))
                self.assertEqual("codeql" in generation,
                                 mode in ("full", "no_ast", "no_docs") or mode.endswith("_mcp"))
                backend.use_codeql_compile_mcp = False
                self.assertNotIn("codeql_compile", backend._mcp_servers("phase3_iter_1", {}))

    def test_no_metaop_and_noql_collection_restrictions(self):
        with tempfile.TemporaryDirectory() as directory:
            backend = PiBackend("test", logging.getLogger(), "rag_whole_no_metaop_noql_mcp", True)
            backend.setup_workspace(directory, {})
            args = backend._mcp_servers("phase3_iter_1", {})["chroma"]["args"]
            self.assertNotIn("codeql_python_metaops", args)
            self.assertIn("--library-only", args)

    def test_prompt_tool_names_match_mcp_namespace(self):
        backend = PiBackend("test", logging.getLogger(), "rag_whole_mcp", True)
        task = {"rule_id": "eval-detected", "description": "Detect eval", "working_dir": "/tmp/pi-test"}
        prompt = backend.create_phase3_initial_prompt(task, False, "", phase2_output="plan")
        self.assertIn("mcp__chroma__chroma_query_documents", prompt)
        self.assertIn("mcp__codeql_compile__codeql_compile", prompt)
        self.assertNotIn("mcp__codeql__mcp__", prompt)

    def test_atomic_catalog_uses_compact_page_and_exact_resolution(self):
        backend = PiBackend("test", logging.getLogger(), "rag_atomic_mcp", True)
        task = {"rule_id": "eval-detected", "description": "Detect eval",
                "working_dir": "/tmp/pi-test"}
        phase2 = backend.create_phase2_prompt(task)
        self.assertIn("mcp__chroma__chroma_get_catalog_page", phase2)
        self.assertIn("limit=80, offset=0", phase2)
        self.assertIn("returned `next_offset`", phase2)
        self.assertNotIn(
            'mcp__chroma__chroma_get_documents(collection_name="codeql_ql_metaop_catalog"',
            phase2)
        phase3 = backend.create_phase3_initial_prompt(
            task, False, "", phase2_output="selected metaop:python_metaop_002")
        self.assertIn("mcp__chroma__chroma_resolve_catalog_entries", phase3)

    def test_atomic_no_metaop_reads_ql_catalog_only(self):
        backend = PiBackend("test", logging.getLogger(), "rag_atomic_no_metaop_mcp", True)
        task = {"rule_id": "eval-detected", "description": "Detect eval",
                "working_dir": "/tmp/pi-test"}
        phase2 = backend.create_phase2_prompt(task)
        self.assertIn('include_kinds=["ql"]', phase2)
        self.assertNotIn('include_kinds=["ql", "metaop"]', phase2)
        self.assertNotIn("Search existing QL queries by meaning", phase2)

    def test_atomic_catalog_full_mode_preserves_fields_with_safe_pages(self):
        backend = PiBackend("test", logging.getLogger(), "rag_atomic_mcp", True)
        task = {"rule_id": "eval-detected", "description": "Detect eval",
                "working_dir": "/tmp/pi-test"}
        with patch.dict(os.environ, {"PI_CATALOG_MODE": "full"}):
            backend.setup_workspace(ROOT / "tmp", task)
            phase2 = backend.create_phase2_prompt(task)
            phase3 = backend.create_phase3_initial_prompt(
                task, False, "", phase2_output="selected metaop:python_metaop_002")
            server_args = backend._mcp_servers("phase2", {})["chroma"]["args"]
        self.assertIn("mcp__chroma__chroma_get_catalog_page_full", phase2)
        self.assertIn("limit=10, offset=0", phase2)
        self.assertNotIn("mcp__chroma__chroma_get_catalog_page(", phase2)
        self.assertNotIn("mcp__chroma__chroma_resolve_catalog_entries", phase3)
        self.assertIn("--catalog-mode", server_args)
        self.assertIn("full", server_args)

    def test_invalid_catalog_mode_fails_before_model_call(self):
        backend = PiBackend("test", logging.getLogger(), "rag_atomic_mcp", True)
        with patch.dict(os.environ, {"PI_CATALOG_MODE": "invalid"}):
            with self.assertRaisesRegex(ValueError, "PI_CATALOG_MODE"):
                backend.setup_workspace(ROOT / "tmp", {})
        with patch.dict(os.environ, {"PI_CATALOG_MODE": "two-stage"}):
            with self.assertRaisesRegex(ValueError, "PI_CATALOG_MODE"):
                backend.setup_workspace(ROOT / "tmp", {})

    def test_shared_prompts_do_not_advertise_compile_mcp(self):
        backend = self.backend()
        task = {"rule_id": "eval-detected", "description": "Detect eval", "working_dir": "/tmp/pi-test"}
        self.assertIn("[PHASE_2_COMPLETE]", backend.create_phase2_prompt(task))
        prompt = backend.create_phase3_initial_prompt(task, False, "", phase2_output="plan")
        self.assertIn("plan", prompt)
        self.assertNotIn("codeql_compile_check", prompt)

    def test_usage_counts_final_messages_once(self):
        message = {"role": "assistant", "usage": {"input": 10, "output": 4,
                   "cacheRead": 3, "cacheWrite": 2, "cost": {"total": 0.01}}}
        raw = "\n".join(json.dumps(event) for event in (
            {"type": "message_update", "message": message},
            {"type": "message_end", "message": message},
            {"type": "result", "success": True, "text": "ok"}))
        usage = self.backend().parse_usage(raw)
        self.assertEqual(usage["total_input_tokens"], 10)
        self.assertEqual(usage["total_cache_read_tokens"], 3)
        self.assertEqual(usage["total_output_tokens"], 4)

    def invoke(self, program, timeout="5"):
        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory, "fake_runner.py")
            script.write_text(program)
            backend = self.backend()
            backend.setup_workspace(directory, {})
            real_spawn = asyncio.create_subprocess_exec

            async def spawn(*args, **kwargs):
                if args[0] == "taskkill":
                    return await real_spawn(*args, **kwargs)
                return await real_spawn(sys.executable, str(script), **kwargs)

            with patch("agent_backends.pi_backend.asyncio.create_subprocess_exec", spawn):
                result = asyncio.run(backend.execute_prompt("generate", {**os.environ, "PI_TIMEOUT_SECONDS": timeout}, directory, "phase3_iter_1"))
            events = Path(directory, "phase3_iter_1_pi_events.jsonl").read_text()
            query = Path(directory, "generated.ql")
            return result, events, query.read_text() if query.exists() else None

    def test_process_contract_and_query_artifact(self):
        result, events, query = self.invoke('''import json,sys,pathlib
request=json.load(sys.stdin)
pathlib.Path(request['cwd'], 'generated.ql').write_text('select 1')
print(json.dumps({'type':'result','success':True,'text':'[PHASE_3_COMPLETE]'}))
''')
        self.assertEqual(result["returncode"], 0)
        self.assertEqual(result["stdout"], "[PHASE_3_COMPLETE]")
        self.assertEqual(query, "select 1")
        self.assertIn('"result"', events)

    def test_missing_or_failed_result_is_not_success(self):
        for program in ("print('{}')", "print('not-json')",
                        "print('{\"type\":\"result\",\"success\":false}')",
                        "print('{\"type\":\"result\",\"success\":true,\"text\":null}')"):
            with self.subTest(program=program):
                self.assertNotEqual(self.invoke(program)[0]["returncode"], 0)

    def test_timeout_kills_child(self):
        result, events, _ = self.invoke(
            "import time; print('{\"type\":\"started\"}', flush=True); time.sleep(30)", "0.05")
        self.assertEqual(result["returncode"], 124)
        self.assertIn('"started"', events)

    def test_missing_node_returns_actionable_error(self):
        with tempfile.TemporaryDirectory() as directory:
            result = asyncio.run(self.backend().execute_prompt("test", {"PI_NODE_PATH": "/nonexistent/pi-node"}, directory, "phase2"))
        self.assertEqual(result["returncode"], 1)
        self.assertIn("PI_NODE_PATH", result["stderr"])


if __name__ == "__main__":
    unittest.main()
