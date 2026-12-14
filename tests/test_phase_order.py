"""Regression coverage for AST -> planning -> query generation stage numbering."""
import asyncio
import json
import logging
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from agent_backends import ABLATION_MODES
from agent_backends.codex_backend import CodexBackend
from ast_extraction import run_phase1
from ql_agent import QLAgentIterative
from utils import save_output_to_chroma


class PhaseOrderTests(unittest.TestCase):
    def test_setup_order_and_cache_numbers_for_all_modes(self):
        for mode in ABLATION_MODES:
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as directory:
                agent = QLAgentIterative(agent_type="codex", ablation_mode=mode)
                agent.temp_dir = directory
                task = SimpleNamespace(rule_id="example", working_dir=directory)
                source = Path(directory) / "source"
                source.mkdir()
                (source / "example.py").write_text("eval(user_input)\n", encoding="utf-8")
                task.source_dir = str(source)
                task.annotations_path = str(Path(directory) / "annotations.json")
                Path(task.annotations_path).write_text(json.dumps({
                    "schema_version": 1, "rule_id": "example", "samples": [{
                        "rule_id": "example", "sample_id": "s1", "label": 1,
                        "file_path": "example.py", "anchor_line": 1, "start_line": 1, "end_line": 1,
                    }],
                }), encoding="utf-8")
                # A stale file must not leak into modes that skip AST.
                ast_csv = Path(directory) / "ast_nodes.csv"
                ast_csv.write_text("AST_SENTINEL", encoding="utf-8")
                events = []
                async def ast(*args):
                    events.append("ast")
                    return {"success": True, "output": "AST", "output_files": {"ast_csv": str(ast_csv)}}
                async def plan(*args):
                    events.append("plan")
                    self.assertEqual(args[-2:], (2, "phase2"))
                    self.assertIn("# Phase 2:", args[1])
                    self.assertEqual(args[1].count("# Task Evidence\n"), 1)
                    self.assertEqual(args[1].count("## Labeled Test Code"), 1)
                    self.assertIn("eval(user_input)", args[1])
                    self.assertIn(">>> s1 | POSITIVE", args[1])
                    self.assertEqual("AST_SENTINEL" in args[1], mode not in ("no_tools", "no_ast", "no_rag_no_feedback"))
                    self.assertIn(Path(directory, "planning_context.txt").read_text(encoding="utf-8"), args[1])
                    return {"success": True, "output": "PLAN"}
                with patch("ql_agent.run_phase1", side_effect=ast), \
                     patch.object(agent, "_execute_single_context_window", side_effect=plan), \
                     patch("ql_agent.save_output_to_chroma") as cache:
                    results = asyncio.run(agent._run_setup_phases(task, None, directory, True, "test_cache"))
                skip_ast = mode in ("no_tools", "no_ast", "no_rag_no_feedback")
                self.assertEqual(events, ["plan"] if skip_ast else ["ast", "plan"])
                self.assertEqual(results[0]["output"], "" if skip_ast else "AST")
                self.assertEqual(results[1]["output"], "PLAN")
                expected = [] if mode in ("no_tools", "no_rag", "no_rag_no_feedback") else ([2] if skip_ast else [1, 2])
                self.assertEqual([c.args[1] for c in cache.call_args_list], expected)

    def test_planning_failure_is_phase2_after_ast(self):
        agent = QLAgentIterative(agent_type="codex", ablation_mode="no_rag")
        with patch("ql_agent.run_phase1", new=AsyncMock(return_value={"success": True, "output": "AST"})) as ast, \
             patch.object(agent, "_execute_single_context_window", new=AsyncMock(return_value={"success": False})), \
             patch("ql_agent.build_planning_context", return_value="evidence"), \
             patch("ql_agent.Path.write_text"):
            with self.assertRaisesRegex(RuntimeError, "Phase 2 failed"):
                asyncio.run(agent._run_setup_phases({}, None, ".", False, ""))
            ast.assert_awaited_once()

    def test_ast_artifact_uses_phase1(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source"
            source.mkdir()
            (source / "example.py").write_text("x = 1\n", encoding="utf-8")
            db = root / "database"
            (db / "db-python").mkdir(parents=True)
            (db / "codeql-database.yml").touch()
            task = SimpleNamespace(rule_id="example", source_dir=source, database_path=db)
            csv = 'element,node_type,file_path,start_line,end_line,start_column,end_column\nx,Name,example.py,1,1,1,1\n'
            with patch("ast_extraction.run_codeql_query_with_bqrs", new=AsyncMock(return_value=csv)):
                result = asyncio.run(run_phase1(SimpleNamespace(logger=logging.getLogger("test")), task, str(root / "out")))
            self.assertTrue(result["success"], result)
            self.assertEqual(result["phase"], 1)
            self.assertTrue(Path(result["output_files"]["phase1_output"]).is_file())
            self.assertFalse((root / "out" / "phase2_output.txt").exists())

    def test_chroma_plan_and_ast_do_not_swap_or_collide(self):
        with tempfile.TemporaryDirectory() as directory:
            collection = Mock()
            client = Mock()
            client.get_collection.return_value = collection
            task = SimpleNamespace(rule_id="example", working_dir=directory)
            plan = "## Sources\nuser input\n## Sinks\neval\n[PHASE_2_COMPLETE]"
            with patch("utils.get_chroma_client", return_value=client):
                save_output_to_chroma({"success": True, "output": "AST summary"}, 1, task, directory, collection_name="cache")
                save_output_to_chroma({"success": True, "output": plan}, 2, task, directory, collection_name="cache")
            self.assertEqual(collection.add.call_count, 2)
            ast, planning = [c.kwargs for c in collection.add.call_args_list]
            self.assertEqual(ast["ids"], ["phase_1_output"])
            self.assertIn("phase_2_output_sources", planning["ids"])
            self.assertEqual(planning["documents"][planning["ids"].index("phase_2_output")], plan)
            self.assertTrue((Path(directory) / "phase2_extracted_sections_example.json").exists())

    def test_retry_history_replaces_duplicate_plan_and_cache_recovery(self):
        backend = CodexBackend("gpt-5", logging.getLogger("test"), "rag_atomic")
        task = {"rule_id": "example", "working_dir": "."}
        prompt = backend.create_refinement_prompt(task, "feedback", 2, "cache")
        self.assertNotIn('ids=["phase_2_output"]', prompt)
        self.assertNotIn('ids=["phase_1_output"]', prompt)
        self.assertIn("Phase 1 AST Results", prompt)
        self.assertIn("### Step 1: Review History", prompt)
        self.assertIn("## Initial Plan", prompt)
        self.assertNotIn("Recover Phase 2 Analysis", prompt)

    def test_long_plan_and_feedback_are_saved_without_loss(self):
        with tempfile.TemporaryDirectory() as directory:
            client = Mock()
            collection = client.get_collection.return_value
            task = SimpleNamespace(rule_id="example", working_dir=directory)
            text = "中文🙂\n " * 5000 + "END_SENTINEL"
            for phase in (2, 4):
                with self.subTest(phase=phase), patch("utils.get_chroma_client", return_value=client):
                    save_output_to_chroma({"success": True, "output": text, "iteration": 7},
                                          phase, task, directory, collection_name="cache")
                    saved = collection.add.call_args.kwargs
                    documents = dict(zip(saved["ids"], saved["documents"]))
                    manifest = json.loads(documents[f"phase_{phase}_output_iteration_7"])
                    restored = "".join(documents[key] for key in manifest["chunk_ids"])
                    self.assertEqual(restored, text)
                    self.assertTrue(all(len(documents[key].encode("utf-8")) <= 10000
                                        for key in manifest["chunk_ids"]))
                    self.assertTrue(all(not meta.get("truncated") for meta in saved["metadatas"]))

    def test_workflow_passes_plan_and_ast_to_generation(self):
        with tempfile.TemporaryDirectory() as directory:
            agent = QLAgentIterative(working_dir=directory, agent_type="codex", ablation_mode="no_rag")
            csv = Path(directory) / "ast_nodes.csv"
            csv.write_text("AST_SENTINEL", encoding="utf-8")
            ast = {"success": True, "output": "AST summary", "output_files": {"ast_csv": str(csv)}}
            plan = {"success": True, "output": "PLAN_SENTINEL"}
            task = SimpleNamespace(rule_id="example", output_dir="runs", max_iteration=1, model="test")
            with patch.object(agent, "setup_chroma_db"), patch.object(agent, "setup_logging"), \
                 patch.object(agent.backend, "setup_workspace"), \
                 patch.object(agent, "_run_setup_phases", new=AsyncMock(return_value=(ast, plan))), \
                 patch.object(agent, "_run_iterative_phase3", new=AsyncMock(return_value={"success": True})) as generate, \
                 patch.object(agent, "_create_cost_usage_summary"), patch.object(agent, "_save_metadata"), \
                 patch.object(agent, "cleanup_mcp_servers", new=AsyncMock()):
                result = asyncio.run(agent.run_iterative_analysis(task, use_cache=False))
            self.assertTrue(result["success"], result)
            self.assertEqual(generate.call_args.kwargs["phase2_output"], "PLAN_SENTINEL")
            self.assertIn("AST_SENTINEL", generate.call_args.kwargs["ast_context"])
            self.assertEqual(result["phase1_output"], "AST summary")
            self.assertEqual(result["phase2_output"], "PLAN_SENTINEL")
