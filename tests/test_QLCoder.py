"""Regression checks for revision coordinates, prompts and paired evaluation."""
import asyncio
import json
import logging
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]
from src.adapter_QLCoder import parse_changed_lines, ast_query, ast_instructions, evaluate_pair, load_source
from src.agent_backends.codex_backend import CodexBackend, _toml_value
from src.agent_backends.codex_backend_QLCoder import CodexBackendQLCoder
from src.ql_agent_QLCoder import QLAgentQLCoder
from src.data_types import IterationResult


class QLCoderTests(unittest.TestCase):
    def test_revision_lines_and_renamed_paths(self):
        changes = parse_changed_lines("""diff --git a/a/Foo.java b/b/Foo.java
--- a/a/Foo.java
+++ b/b/Foo.java
@@ -10,3 +20,4 @@
 same
-old
+new1
+new2
 same
@@ -30 +41 @@
-old2
+new3
diff --git a/c/Foo.java b/c/Foo.java
--- a/c/Foo.java
+++ b/c/Foo.java
@@ -1 +1 @@
-old
+new
""")
        self.assertEqual(changes["vulnerable"], {"a/Foo.java": {10, 11, 12, 30}, "c/Foo.java": {1}})
        self.assertEqual(changes["fixed"], {"b/Foo.java": {20, 21, 22, 23, 41}, "c/Foo.java": {1}})
        query = ast_query(changes["vulnerable"])
        self.assertIn('getRelativePath() = "a/Foo.java"', query)
        self.assertNotIn("getBaseName", query)

    def test_addition_only(self):
        changes = parse_changed_lines("diff --git a/A.java b/A.java\n--- /dev/null\n+++ b/A.java\n@@ -0,0 +1 @@\n+class A {}")
        self.assertEqual(changes["vulnerable"], {})
        self.assertEqual(changes["fixed"], {"A.java": {1}})
        self.assertIn("(1 = 0)", ast_query(changes["vulnerable"]))

    def test_added_guard_keeps_vulnerable_context(self):
        changes = parse_changed_lines("diff --git a/A.java b/A.java\n--- a/A.java\n+++ b/A.java\n@@ -5,2 +5,3 @@\n before\n+guard\n after")
        self.assertEqual(changes["vulnerable"]["A.java"], {5, 6})
        self.assertEqual(changes["fixed"]["A.java"], {5, 6, 7})

    def test_ast_exact_retrieval(self):
        task = SimpleNamespace(ast_cache="cve_ast_cache_QLCoder", ast_key="revision-key")
        prompt = ast_instructions(task, {"counts": {"vulnerable": 201, "fixed": 0}})
        self.assertIn("offset=0", prompt)
        self.assertIn("Increase offset by 100", prompt)
        self.assertIn('"cache_key": "revision-key"', prompt)
        self.assertIn('"db_type": "fixed"', prompt)

    def test_paired_success_ignores_unrelated_fixed_alerts(self):
        result = IterationResult(1, compilation_successful=True, success=True,
                                 vuln_eval_result={"vulnerable": {"num_tp_results_method": 1},
                                                   "fixed": {"recall_method": False, "num_results": 9}})
        agent = object.__new__(QLAgentQLCoder)
        self.assertTrue(agent._is_iteration_successful(result))
        result.vuln_eval_result["fixed"]["recall_method"] = True
        self.assertFalse(agent._is_iteration_successful(result))
        result.vuln_eval_result["fixed"]["recall_method"] = False
        result.success = False
        self.assertFalse(agent._is_iteration_successful(result))

    def test_failed_execution_cannot_be_fixed_zero_hits(self):
        process = SimpleNamespace(returncode=2, communicate=AsyncMock(return_value=(b"", b"query failed")))
        task = SimpleNamespace(qlcoder_root="/qlcoder", vuln_db_path="/vul", fixed_db_path="/fix")
        with patch("src.adapter_QLCoder.load_source") as source, patch(
                "src.adapter_QLCoder.asyncio.create_subprocess_exec", AsyncMock(return_value=process)):
            with self.assertRaisesRegex(RuntimeError, "vulnerable execution failed"):
                asyncio.run(evaluate_pair(task, "/q.ql", "/tmp", 1, logging.getLogger(__name__)))
            source.return_value.evaluation.QueryEvaluator.assert_not_called()

    def test_chroma_allowlist_keeps_existing_sources(self):
        backend = CodexBackendQLCoder("test", logging.getLogger(__name__), ablation_mode="rag_atomic_no_metaop_mcp")
        backend.qlcoder_root = "/qlcoder"
        backend.config_args = ["-c", "mcp_servers=" + _toml_value({"chroma": {"args": ["mcp.py", "--allow", "java"]}}),
                               "-c", "permissions=" + _toml_value({"experiment": {"filesystem": {"/runtime": "deny"}}})]
        with patch.object(CodexBackend, "_write_codex_config"):
            backend._write_codex_config(True, True)
        servers = tomllib.loads(backend.config_args[1])["mcp_servers"]
        self.assertEqual(servers["chroma"]["args"][-2:], ["java", "cve_ast_cache_QLCoder"])
        permissions = tomllib.loads(backend.config_args[3])["permissions"]
        self.assertEqual(permissions["experiment"]["filesystem"]["/qlcoder"], "deny")

    def test_existing_workflow_receives_dual_ast_and_evaluation(self):
        with tempfile.TemporaryDirectory() as directory:
            task = SimpleNamespace(cve_id="CVE-test", rule_id="CVE-test", language="java",
                                   model="test", max_iteration=1, output_dir=directory,
                                   database_path="/vul", description="repair diff",
                                   ast_cache="cve_ast_cache_QLCoder", ast_key="key")
            agent = QLAgentQLCoder(model="test", ablation_mode="rag_whole_no_metaop_mcp")

            async def execute(prompt, env, cwd, phase_name):
                if phase_name.startswith("phase3"):
                    Path(cwd, "CVE-test-query-iter-1.ql").write_text("import java")
                return dict(returncode=0, stdout="- Query structure: problem", stderr="", api_usage={})

            pair = {"vulnerable": {"num_results": 1, "num_tp_results_method": 1},
                    "fixed": {"num_results": 0, "recall_method": False}}
            with patch.object(agent.backend, "setup_workspace"), patch.object(
                    agent.backend, "execute_prompt", side_effect=execute), patch(
                    "src.ql_agent_QLCoder.prepare_ast", AsyncMock(return_value={"counts": {"vulnerable": 2, "fixed": 3}})), patch(
                    "src.ql_agent_QLCoder.compile_query_once", AsyncMock(return_value="COMPILATION SUCCESS")), patch(
                    "src.ql_agent_QLCoder.evaluate_pair", AsyncMock(return_value=pair)):
                result = asyncio.run(agent.run_iterative_analysis(task, use_cache=False))
            self.assertTrue(result["success"], result.get("error"))
            prompts = list(Path(directory).rglob("phase3*prompt.txt"))
            self.assertEqual(len(prompts), 1)
            prompt = prompts[0].read_text()
            self.assertIn("cve_ast_cache_QLCoder", prompt)
            self.assertNotIn("Complete AST nodes for the single source file", prompt)
            self.assertEqual(len(list(Path(directory).rglob("evaluation_iter_1_QLCoder.json"))), 1)

    @unittest.skipUnless(Path("/qlcoder/src/evaluation.py").is_file(), "Mount QLCoder source to test original evaluator")
    def test_original_evaluator_target_method_matching(self):
        evaluator_type = load_source("/qlcoder").evaluation.QueryEvaluator
        filename = "src/main/java/com/diffplug/gradle/ZipMisc.java"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cache = root / "vulnerable_project_structure"
            cache.mkdir()
            (cache / "classes.csv").write_text(f"name,file,start_line,end_line\nZipMisc,{filename},1,300\n")
            (cache / "methods.csv").write_text(f"name,file,start_line,end_line\nunzip,{filename},176,190\nother,{filename},200,210\n")
            evaluator = evaluator_type(directory, "CVE-2022-26049", "", str(root / "eval.json"), str(root / "database-vul"))
            for line, expected in ((180, True), (205, False)):
                sarif = root / "test.sarif"
                sarif.write_text(json.dumps({"runs": [{"results": [{"locations": [{"physicalLocation": {
                    "artifactLocation": {"uri": filename}, "region": {"startLine": line}}}]}]}]}))
                result = evaluator.evaluate_sarif_result(str(sarif), "query.ql", str(root / "database-vul"))
                self.assertEqual(result["recall_method"], expected)


if __name__ == "__main__":
    unittest.main()
