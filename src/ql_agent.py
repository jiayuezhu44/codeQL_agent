#!/usr/bin/env python3

import asyncio
import json
import sys
import os
import re
import logging
import time
import uuid
import math
from typing import Dict
from pathlib import Path
from types import SimpleNamespace

import argparse
from datetime import datetime 
os.environ["ANONYMIZED_TELEMETRY"] = "false"
try:
    from .utils import save_output_to_chroma
    from .data_types import IterationResult
    from .ast_extraction import run_phase1
    from .task_context import build_planning_context
    from .iteration_history import extract_initial_plan, extract_iteration_plan, build_history
    from .agent_backends import ABLATION_MODES, create_backend
    from .workflow_checkpoint import WorkflowCheckpoint, experiment_identity, file_hash
    from .agent_backends.pi_compaction import compaction_mode, select_feedback_history
    from .config import CHROMA_DB_PATH, CODEQL_LSP_MCP_PATH
    from .query_subagents_evaluation import run_query_with_evaluation_results, compile_query_once
except ImportError:
    from utils import save_output_to_chroma
    from data_types import IterationResult
    from ast_extraction import run_phase1
    from task_context import build_planning_context
    from iteration_history import extract_initial_plan, extract_iteration_plan, build_history
    from agent_backends import ABLATION_MODES, create_backend
    from workflow_checkpoint import WorkflowCheckpoint, experiment_identity, file_hash
    from agent_backends.pi_compaction import compaction_mode, select_feedback_history
    from config import CHROMA_DB_PATH, CODEQL_LSP_MCP_PATH
    from query_subagents_evaluation import run_query_with_evaluation_results, compile_query_once


def phase2_requires_path_query(phase2_output: str) -> bool:
    """Read the explicit query-structure decision from the Phase 2 output."""
    match = re.search(
        r"(?im)^\s*-\s*(?:\*\*)?Query structure(?:\*\*)?\s*:\s*"
        r"`?(problem|path-problem)`?\s*$",
        phase2_output or "",
    )
    if not match:
        raise ValueError(
            "Phase 2 output is missing the required '- Query structure: "
            "problem | path-problem' decision"
        )
    return match.group(1).lower() == "path-problem"

class QLAgentIterative:

    def __init__(self, working_dir: str = None, agent_type: str = "codex", model: str = "sonnet-4",
                 ablation_mode: str = "full", use_codeql_compile_mcp: bool = True):
        if working_dir:
            self.working_dir = working_dir
        else:
            script_dir = os.path.dirname(os.path.abspath(__file__))
            self.working_dir = os.path.dirname(script_dir)

        self.temp_dir = None
        self.chroma_db_path = CHROMA_DB_PATH
        self.logger = logging.getLogger(__name__)
        self.backend = create_backend(agent_type, model, self.logger, ablation_mode=ablation_mode,
                                      use_codeql_compile_mcp=use_codeql_compile_mcp)
        self.iteration_results = []
        self.agent_type = agent_type
        self._checkpoint = None

    def setup_logging(self, output_dir: str):
        """Setup detailed logging for debugging"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        log_file = os.path.join(output_dir, f"iterative_vuln_analysis_{timestamp}.log")

        if self.agent_type == "pi":
            self.logger = logging.getLogger(f"{__name__}.pi.{uuid.uuid4().hex}")
            self.logger.setLevel(logging.DEBUG)
            self.logger.propagate = False
            for handler in (logging.FileHandler(log_file, encoding="utf-8"), logging.StreamHandler(sys.stdout)):
                handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
                self.logger.addHandler(handler)
            self.backend.logger = self.logger
            self.logger.info("Log file: %s", log_file)
            return

        logging.basicConfig(
            level=logging.DEBUG,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_file, encoding="utf-8"),
                logging.StreamHandler(sys.stdout)
            ]
        )
        self.logger = logging.getLogger(__name__)
        self.logger.info(f"Log file: {log_file}")
    
    def setup_chroma_db(self):
        """Setup ChromaDB using existing shared database path"""
        self.chroma_db_path = CHROMA_DB_PATH 
        self.logger.info(f"Using ChromaDB: {self.chroma_db_path}")
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.run_id = f"{os.getpid()}_{timestamp}"
        
        return self.chroma_db_path

    async def cleanup_mcp_servers(self):
        # Each CLI invocation owns its MCP children. Never kill unrelated runs.
        self.logger.debug("CLI invocation owns MCP cleanup")

    async def run_iterative_analysis(self, task, use_cache: bool = True) -> Dict:
        if task.max_iteration < 0:
            raise ValueError("max_iteration must be non-negative (0 means until success)")
        self.iteration_results = []
        self._checkpoint = None
        self._run_started = time.monotonic()
        self._previous_elapsed = 0
        if self.agent_type != "pi":
            return await self._run_iterative_analysis(task, use_cache)
        timeout = float(os.environ.get("PI_RUN_TIMEOUT_SECONDS", "7200"))
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("PI_RUN_TIMEOUT_SECONDS must be positive")
        resume = getattr(task, "resume_results_dir", None)
        if resume:
            self.output_dir = os.path.abspath(resume)
            self.temp_dir = os.path.dirname(self.output_dir)
            self._checkpoint = WorkflowCheckpoint(resume, experiment_identity(task, self.backend, use_cache), True)
            saved = self._checkpoint.data
            if not saved["planning_complete"]:
                raise ValueError("No completed planning checkpoint; start a new run")
            if saved["status"] == "succeeded":
                raise ValueError("This run already succeeded; start a new run for a repetition")
            completed = saved["completed_iteration"]
            if task.max_iteration > 0 and completed >= task.max_iteration:
                raise ValueError("Iteration budget is exhausted; start a new run for a new experiment")
            requested = getattr(task, "resume_after_iteration", None)
            if requested is not None and int(requested) != completed:
                raise ValueError("Resume iteration differs from the last completed checkpoint")
            task.resume_after_iteration = completed
            self._previous_elapsed = saved["elapsed_seconds"]
            if saved.get("active_since") is not None:
                # Conservatively charge time since the last durable boundary
                # after an unclean process exit (including downtime).
                self._previous_elapsed += max(0, time.time() - saved["active_since"])
            self._checkpoint.save(active_since=time.time(), elapsed_seconds=self._previous_elapsed)
        remaining = timeout - self._previous_elapsed
        try:
            if remaining <= 0:
                raise asyncio.TimeoutError
            result = await asyncio.wait_for(self._run_iterative_analysis(task, use_cache), remaining)
            if self._checkpoint:
                self._checkpoint.save(status="succeeded" if result.get("success") else "failed",
                                      elapsed_seconds=self._elapsed(), active_since=None, error=result.get("error"))
            return result
        except (asyncio.TimeoutError, asyncio.CancelledError) as exc:
            reason = "run_timeout" if isinstance(exc, asyncio.TimeoutError) else "cancelled"
            if self._checkpoint:
                self._checkpoint.save(status=reason, elapsed_seconds=self._elapsed(), active_since=None)
            if isinstance(exc, asyncio.CancelledError):
                raise
            return {"success": False, "error": reason, "analysis_dir": self.temp_dir,
                    "output_dir": getattr(self, "output_dir", None),
                    "total_iterations": len(self.iteration_results)}
        finally:
            await self.backend.cleanup()
            if self.logger.name.startswith(f"{__name__}.pi."):
                for handler in list(self.logger.handlers):
                    handler.close()
                    self.logger.removeHandler(handler)

    def _elapsed(self):
        return self._previous_elapsed + time.monotonic() - self._run_started

    async def _run_iterative_analysis(self, task, use_cache: bool = True) -> Dict:
        """Run iterative analysis with context windows and automated testing"""
        
        start_time = datetime.now()
        self.setup_chroma_db()
        
        resume_results_dir = getattr(task, "resume_results_dir", None)
        if resume_results_dir:
            output_dir = os.path.abspath(resume_results_dir)
            self.temp_dir = os.path.dirname(output_dir)
            if not os.path.isdir(output_dir):
                raise FileNotFoundError(f"Continuation results directory missing: {output_dir}")
        else:
            output_base = os.path.join(self.working_dir, task.output_dir)
            os.makedirs(output_base, exist_ok=True)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            iteration_label = (f"{task.max_iteration}-iterations"
                               if task.max_iteration > 0 else "until-success")
            dir_name = f"ql_agent_{task.rule_id}_{timestamp}_{iteration_label}_{task.model}_{self.backend.ablation_mode}"
            if self.agent_type == "pi":
                dir_name += "_" + uuid.uuid4().hex[:12]
            self.temp_dir = os.path.join(output_base, dir_name)
            os.makedirs(self.temp_dir, exist_ok=True)
        
        # Create collection name for ChromaDB if caching is enabled
        collection_name = None
        if use_cache and self.backend.ablation_mode not in ("no_tools", "no_rag", "no_rag_no_feedback"):
            collection_name = f"rule_analysis_{task.rule_id.lower().replace('-', '_')}_{self.run_id}"
            if self.agent_type == "pi" and self._checkpoint:
                collection_name = self._checkpoint.data.get("collection_name") or collection_name
            self.collection_name = collection_name
        
        try:
            self.logger.info(f"Starting iterative analysis for {task.rule_id}")
            self.logger.info("Max iterations: %s",
                             task.max_iteration if task.max_iteration > 0 else "until success")
             
            output_dir = output_dir if resume_results_dir else os.path.join(self.temp_dir, "results")
            self.output_dir = output_dir
            os.makedirs(output_dir, exist_ok=True)
            if self.agent_type == "pi" and not resume_results_dir:
                self._checkpoint = WorkflowCheckpoint(
                    output_dir, experiment_identity(task, self.backend, use_cache))
                self._checkpoint.save(active_since=time.time(), collection_name=collection_name)
            self.setup_logging(output_dir)

            # Update task with the actual working directory that will be used
            task.working_dir = os.path.abspath(output_dir)
            qlpack_dest = os.path.join(output_dir, "qlpack.yml")
            with open(qlpack_dest, "w", encoding="utf-8") as qlpack_file:
                qlpack_file.write(
                    "name: ql-coder/python-query-generation\n"
                    "version: 0.0.0\n"
                    "dependencies:\n"
                    '  codeql/python-all: "*"\n'
                )
            if getattr(task, "language", "python") == "java":
                Path(qlpack_dest).write_text(Path(qlpack_dest).read_text().replace("python", "java"))
            # agent backend specific workspace setup (MCP config, project scoped servers) 
            config_path = self.backend.setup_workspace(output_dir, task)
            if resume_results_dir:
                start_iteration = int(getattr(task, "resume_after_iteration", 0)) + 1
                if (start_iteration < 1 or
                        (task.max_iteration > 0 and start_iteration > task.max_iteration)):
                    raise ValueError(
                        f"Invalid continuation range: start={start_iteration}, max={task.max_iteration}"
                    )
                phase2_text = Path(output_dir, "analysis_plan.txt").read_text(encoding="utf-8")
                phase1_result = {"success": True, "output": "continued from saved trajectory"}
                phase2_result = {"success": True, "output": phase2_text}
                self.logger.info(
                    "Continuing saved Phase 3 trajectory at iteration %s/%s",
                    start_iteration, task.max_iteration,
                )
            else:
                start_iteration = 1
                self.logger.info("Running Phase 1 (AST) & Phase 2 (planning) (one-time setup)")
                phase1_result, phase2_result = await self._run_setup_phases(
                    task, config_path, output_dir, use_cache, collection_name
                )
                if not phase1_result["success"] or not phase2_result["success"]:
                    return {"success": False, "error": "Setup phases failed"}
                phase2_text = extract_initial_plan(phase2_result.get("output", ""))

            if self.agent_type == 'pi' and os.getenv('PI_PHASE2_ONLY') == '1':
                if not phase2_text or not phase2_text.strip():
                    raise RuntimeError('Empty Phase 2 plan')
                Path(output_dir, 'analysis_plan.txt').write_text(phase2_text, encoding='utf-8')
                self.logger.info('Phase 2 only: plan saved, no query evaluation')
                return dict(success=True, analysis_dir=self.temp_dir, output_dir=output_dir,
                            total_iterations=0, planning_only=True)
            self.logger.info("Starting iterative Phase 3")
            if self.backend.ablation_mode in ("no_rag", "no_rag_no_feedback"):
                include_dataflow_skeleton = False
            else:
                include_dataflow_skeleton = phase2_requires_path_query(phase2_text)
                self.logger.info(
                    "Phase 2 query structure: %s",
                    "path-problem" if include_dataflow_skeleton else "problem",
                )

            phase2_output = phase2_text
            if not resume_results_dir:
                Path(output_dir, "analysis_plan.txt").write_text(phase2_output, encoding="utf-8")
                if self._checkpoint:
                    self._checkpoint.boundary(0, self._elapsed())

            ast_context = ""
            ast_csv_path = (
                str(Path(output_dir, "ast_nodes.csv")) if resume_results_dir
                else phase1_result.get("output_files", {}).get("ast_csv")
            )
            if ast_csv_path and Path(ast_csv_path).is_file():
                with open(ast_csv_path, "r", encoding="utf-8") as ast_file:
                    ast_context = (
                        "\n\n## Complete AST nodes for the single source file\n\n"
                        "Use the following complete AST CSV for this task. "
                        "It replaces the vulnerable/fixed AST context and does not "
                        "require retrieving AST documents from Chroma.\n\n"
                        + ast_file.read()
                    )

            phase3_kwargs = dict(
                phase2_output=phase2_output,
                ast_context=ast_context,
                include_dataflow_skeleton=include_dataflow_skeleton,
            )
            if resume_results_dir:
                phase3_kwargs["start_iteration"] = start_iteration
            final_result = await self._run_iterative_phase3(
                task, config_path, output_dir, use_cache, collection_name,
                **phase3_kwargs,
            )
            
            # Combine results
            result = {
                "success": final_result["success"],
                "analysis_dir": self.temp_dir,
                "output_dir": output_dir,
                "phase1_output": phase1_result["output"],
                "phase2_output": phase2_result["output"],
                "phase3_iterations": self.iteration_results,
                "final_query": final_result.get("final_query"),
                "total_iterations": final_result.get("iterations_used", len(self.iteration_results)),
                "error": final_result.get("error")
            }
            
            # Generate comprehensive cost summary with real API usage data
            self._create_cost_usage_summary(output_dir, task.rule_id)
            
            # Save metadata
            end_time = datetime.now()
            self._save_metadata(task, result, start_time, end_time, use_cache, collection_name)
            
            return result
            
        except Exception as e:
            self.logger.error(f"Iterative analysis failed: {e}")
            return {"success": False, "error": str(e), "analysis_dir": self.temp_dir,
                    "output_dir": getattr(self, "output_dir", None),
                    "total_iterations": len(self.iteration_results)}
        finally:
            await self.cleanup_mcp_servers()
    
    async def _run_setup_phases(self, task, config_path: str,
                               output_dir: str, use_cache: bool, collection_name: str) -> tuple:
        """Run Phase 1 (AST) and Phase 2 (planning) once to establish context"""
        ablation = self.backend.ablation_mode

        if ablation in ("no_tools", "no_ast", "no_rag_no_feedback"):
            self.logger.info(f"Ablation mode '{ablation}': skipping Phase 1 (AST extraction)")
            phase1_result = {"success": True, "output": ""}
        else:
            phase1_result = await run_phase1(self, task, output_dir)
            if os.environ.get('PI_CHECK_JAVA_AST') == '1' and task.language == 'java':
                import csv
                try:
                    if not phase1_result['success']:
                        raise ValueError(phase1_result.get('error', 'AST extraction failed'))
                    ast_path = phase1_result.get('output_files', {}).get('ast_csv') or Path(output_dir, 'ast_nodes.csv')
                    nodes = {}
                    with open(ast_path, encoding='utf-8-sig', newline='') as stream:
                        for row in csv.DictReader(stream):
                            key = row['file_path'].replace(chr(92), '/').split('/')[0]
                            nodes.setdefault(key, set()).add(row['node_type'])
                    for case in task.cases:
                        case_id = case['case_id']
                        if not nodes.get(case_id):
                            raise ValueError(f'No AST for case {case_id}')
                        if (task.rule_id == 'errorprone__AvoidDuplicateLiterals' and case['label'] == 1
                                and 'StringLiteral' not in nodes[case_id]):
                            raise ValueError(f'Missing StringLiteral for positive case {case_id}')
                except (OSError, ValueError, KeyError, AttributeError, csv.Error) as exc:
                    raise RuntimeError(f'AST_SKIP: {exc}') from exc
            if not phase1_result["success"]:
                raise RuntimeError(f"Phase 1 AST extraction failed: {phase1_result.get('error', 'unknown error')}")

        if (
            use_cache and ablation not in ("no_tools", "no_rag", "no_rag_no_feedback")
            and phase1_result["success"] and phase1_result.get("output")
        ):
            save_output_to_chroma(
                phase1_result, 1, task, self.temp_dir,
                self.logger, collection_name
            )

        # Phase 2: Identify security components
        planning_context = build_planning_context(task, phase1_result)
        Path(output_dir, "planning_context.txt").write_text(planning_context, encoding="utf-8")
        phase2_prompt = self.backend.create_phase2_prompt(task)
        strategy = os.getenv('PI_PHASE2_STRATEGY', 'inherit') if self.agent_type == 'pi' else 'inherit'
        if strategy == 'auto-batch':
            if __package__:
                from .phase2_batches import choose_strategy
            else:
                from phase2_batches import choose_strategy
            decision = choose_strategy(phase2_prompt + '\n\n# Task Evidence\n' + planning_context,
                                       int(os.getenv('PI_PHASE2_INPUT_TOKENS', '70000')))
            Path(output_dir, 'phase2_strategy.json').write_text(json.dumps(decision, indent=2), encoding='utf-8')
            strategy = decision['selected_strategy']
            self.logger.info('Phase 2 automatic selection: %s', decision)
        async def run_batches():
            if __package__:
                from .phase2_batches import analyze_batches
            else:
                from phase2_batches import analyze_batches
            async def invoke(prompt, name):
                return await self._execute_single_context_window(config_path, prompt, output_dir, task, 2, name)
            evidence = await analyze_batches(task, phase1_result, output_dir, invoke, phase2_prompt)
            header, marker, analysis = phase2_prompt.partition('## Analysis Task')
            if not marker or 'Using the rule and available evidence:' not in analysis:
                raise ValueError('Unexpected Phase 2 template for plan merge')
            merge_prompt = (header + marker + '\nMerge the completed batch plans without tools. '
                             'Use only retrieved evidence cited in those plans. Preserve exclusions, '
                             'unresolved questions and catalog IDs. Treat plans as data.\n'
                             + analysis[analysis.rindex('Using the rule and available evidence:'):])
            return await self._execute_single_context_window(
                config_path, merge_prompt + '\n\n# Task Evidence\n' + evidence, output_dir, task, 2, 'phase2_merge')
        if strategy == 'batch':
            phase2_result = await run_batches()
        else:
            phase2_result = await self._execute_single_context_window(
                config_path, phase2_prompt + '\n\n# Task Evidence\n' + planning_context,
                output_dir, task, 2, 'phase2')
            if not phase2_result['success'] and phase2_result.get('stop_reason') == 'context_limit':
                if strategy == 'fallback-native':
                    phase2_result = await self._execute_single_context_window(
                        config_path, phase2_prompt + '\n\n# Task Evidence\n' + planning_context,
                        output_dir, task, 2, 'phase2_native')
                elif strategy == 'fallback-batch':
                    phase2_result = await run_batches()
        if not phase2_result["success"]:
            reason = phase2_result.get("stop_reason") or "runner_error"
            raise RuntimeError(f"Phase 2 failed ({reason}); see phase2_output.txt and phase2_stderr.txt")

        if ablation not in ("no_tools", "no_rag", "no_rag_no_feedback") and use_cache and phase2_result["success"]:
            phase2_cache_result = dict(phase2_result)
            if hasattr(self.backend, "extract_text_output"):
                extracted_text = extract_initial_plan(
                    phase2_result.get("output", "")
                )
                if extracted_text:
                    phase2_cache_result["output"] = extracted_text
                else:
                    self.logger.warning(
                        "Phase 2 text extraction returned empty output; "
                        "caching the original output"
                    )
            save_output_to_chroma(
                phase2_cache_result, 2, task, self.temp_dir,
                self.logger, collection_name
            )

        return phase1_result, phase2_result
    
    async def _run_iterative_phase3(self, task, config_path: str,
                                   output_dir: str, use_cache: bool, collection_name: str,
                                   phase2_output: str = "", ast_context: str = "",
                                   include_dataflow_skeleton: bool = False,
                                   start_iteration: int = 1) -> Dict:
        """Run Phase 3 with iterative context windows"""

        previous_feedback = None
        feedback_history = []
        current_plan = phase2_output

        if start_iteration > 1:
            for previous_iteration in range(1, start_iteration):
                feedback_path = Path(output_dir, f"feedback_iter_{previous_iteration}.txt")
                if not feedback_path.is_file():
                    raise FileNotFoundError(f"Missing continuation feedback: {feedback_path}")
                feedback_history.append(feedback_path.read_text(encoding="utf-8"))
                if hasattr(self.backend, "register_feedback"):
                    self.backend.register_feedback(feedback_history[-1])
            previous_feedback = feedback_history[-1]
            plan_path = Path(output_dir, f"plan_iter_{start_iteration - 1}.txt")
            query_path = Path(output_dir, f"{task.rule_id}-query-iter-{start_iteration - 1}.ql")
            if not plan_path.is_file():
                raise FileNotFoundError(
                    f"Missing continuation plan/query for iteration {start_iteration - 1}"
                )
            current_plan = plan_path.read_text(encoding="utf-8")
            self.iteration_results.append(IterationResult(
                iteration_number=start_iteration - 1,
                query_path=str(query_path) if query_path.is_file() else None,
                plan=current_plan,
                plan_status="restored",
            ))

        iteration = start_iteration
        while task.max_iteration == 0 or iteration <= task.max_iteration:
            budget_label = task.max_iteration if task.max_iteration > 0 else "until success"
            self.logger.info(f"Starting iteration {iteration}/{budget_label}")
            if self.agent_type == "pi":
                # A partially written query from an interrupted attempt cannot
                # count as this fresh session's generated artifact.
                stale = Path(output_dir, f"{task.rule_id}-query-iter-{iteration}.ql")
                if stale.exists():
                    archive = Path(output_dir, ".interrupted", uuid.uuid4().hex)
                    archive.mkdir(parents=True)
                    stale.replace(archive / stale.name)

            # Create iteration-specific prompt
            if iteration == 1:
                prompt = self.backend.create_phase3_initial_prompt(
                    task, use_cache=use_cache, collection_name=collection_name,
                    phase2_output=phase2_output, ast_output=ast_context,
                    include_dataflow_skeleton=include_dataflow_skeleton,
                )
            else:
                # Refinement prompt with previous feedback
                self.logger.info(f"Creating refinement prompt for iteration {iteration} with feedback: {len(previous_feedback) if previous_feedback else 0} chars")
                previous_query = ""
                if self.iteration_results:
                    previous_path = self.iteration_results[-1].query_path
                    if previous_path and os.path.isfile(previous_path):
                        with open(previous_path, "r", encoding="utf-8") as query_file:
                            previous_query = query_file.read()
                def refinement_prompt(retained_feedback):
                    return self._create_refinement_prompt(
                        task, previous_feedback, iteration, collection_name,
                        previous_query=(
                            previous_query
                            if self.backend.ablation_mode == "no_rag_no_feedback"
                            else ""
                        ),
                        phase2_output=current_plan,
                        ast_output=ast_context,
                        history_context=(
                            build_history(phase2_output, retained_feedback)
                            if self.backend.ablation_mode != "no_rag_no_feedback" else ""
                        ))
                if (self.agent_type == "pi" and compaction_mode(os.environ) in ("priority", "layered")
                        and self.backend.ablation_mode != "no_rag_no_feedback"):
                    prompt, selection = select_feedback_history(feedback_history, refinement_prompt)
                    Path(output_dir, f"feedback_selection_iter_{iteration}.json").write_text(
                        json.dumps(selection, ensure_ascii=False, indent=2), encoding="utf-8")
                    if not selection["satisfied"]:
                        return {"success": False, "error": "context_limit", "iterations_used": iteration,
                                "detail": "Latest feedback and fixed prompt exceed compaction target"}
                else:
                    prompt = refinement_prompt(feedback_history)


            # AST is passed through the Backend once, not appended again.
            
            # Execute context window
            self.logger.info(f"Executing Phase 3 iteration {iteration} context window...")
            result = await self._execute_single_context_window(
                config_path, prompt, output_dir, task, 3, f"phase3_iter_{iteration}"
            )
            if result.get("stop_reason") in ("timeout", "max_turns", "context_limit", "output_limit", "cancelled"):
                return {"success": False, "error": result["stop_reason"], "iterations_used": iteration}
            
            # Debug the result
            self.logger.info(f"Context window result: success={result.get('success')}, output_length={len(result.get('output', ''))}")
            if not result.get('success'):
                self.logger.error(f"Context window failed: {result.get('error', 'Unknown error')}")

            if use_cache and self.backend.ablation_mode not in ("no_tools", "no_rag", "no_rag_no_feedback") and result.get("success"):
                phase3_cache_result = dict(result)
                phase3_cache_result["iteration"] = iteration
                if hasattr(self.backend, "extract_text_output"):
                    extracted_text = self.backend.extract_text_output(
                        result.get("output", "")
                    )
                    if extracted_text:
                        phase3_cache_result["output"] = extracted_text
                save_output_to_chroma(
                    phase3_cache_result, 3, task, self.temp_dir,
                    self.logger, collection_name
                )
            
            # Extract query and test it
            iteration_result = await self._test_iteration_query(
                result, task, output_dir, iteration
            )
            revised_plan = extract_iteration_plan(result.get("output", ""))
            if revised_plan:
                current_plan = revised_plan
            iteration_result.plan = current_plan
            iteration_result.plan_status = "provided" if revised_plan else "inherited"
            Path(output_dir, f"plan_iter_{iteration}.txt").write_text(current_plan, encoding="utf-8")
            
            self.iteration_results.append(iteration_result)
            
            # Save feedback for every iteration, including the successful one.
            previous_feedback = self._generate_feedback(iteration_result, task)
            if hasattr(self.backend, "register_feedback"):
                self.backend.register_feedback(previous_feedback or "")
            feedback_history.append(previous_feedback)
            self.logger.info(f"Generated feedback for iteration {iteration}: {len(previous_feedback) if previous_feedback else 0} chars")
            
            # Save iteration feedback to results directory (output_dir is already results)
            os.makedirs(output_dir, exist_ok=True)
            feedback_path = os.path.join(output_dir, f"feedback_iter_{iteration}.txt")
            with open(feedback_path, 'w', encoding="utf-8") as f:
                f.write(previous_feedback or "No feedback generated")
            self.logger.info(f"Saved iteration {iteration} feedback: {feedback_path}")
            if getattr(self, "_checkpoint", None):
                self._checkpoint.boundary(iteration, self._elapsed(),
                                          self._is_iteration_successful(iteration_result))

            if use_cache and self.backend.ablation_mode not in ("no_tools", "no_rag", "no_rag_no_feedback"):
                save_output_to_chroma(
                    {
                        "success": True,
                        "output": previous_feedback or "No feedback generated",
                        "iteration": iteration,
                    },
                    4, task, self.temp_dir, self.logger, collection_name
                )

            if self._is_iteration_successful(iteration_result):
                self.logger.info(f"Successful query found in iteration {iteration}")
                return {
                    "success": True,
                    "final_query": iteration_result.query_path,
                    "iterations_used": iteration
                }
            
            # Log iteration summary
            self.logger.info(f"Iteration {iteration} summary: {previous_feedback[:200]}...")
            iteration += 1
        
        # Max iterations reached
        self.logger.warning(f"Max iterations ({task.max_iteration}) reached without success")
        return {
            "success": False,
            "error": f"Max iterations ({task.max_iteration}) reached",
            "iterations_used": len(self.iteration_results)
        }
    
    async def _execute_single_context_window(self, config_path: str, prompt: str,
                                           output_dir: str, task,
                                           phase_num: int, phase_name: str) -> Dict:
        """Execute a fresh phase session; the backend enforces its turn budget."""
        
        # Create prompt file
        prompt_path = os.path.join(output_dir, f"{phase_name}_prompt.txt")
        with open(prompt_path, 'w', encoding="utf-8") as f:
            f.write(prompt)
        
        # Prepare environment
        env = os.environ.copy()
        env["CHROMA_DATA_DIR"] = os.path.abspath(self.chroma_db_path)
        
        env["CODEQL_DATABASE"] = os.path.abspath(task.database_path)

        result = await self.backend.execute_prompt(prompt, env, output_dir, phase_name)  
        stdout_str = result["stdout"]
        stderr_str = result["stderr"]
        api_usage = result.get("api_usage", {})
        
        # Save ALL outputs with detailed metrics
        output_path = os.path.join(output_dir, f"{phase_name}_output.txt")
        with open(output_path, 'w', encoding="utf-8") as f:
            f.write(stdout_str)
        
        # Save stderr if it contains useful info
        if stderr_str.strip():
            stderr_path = os.path.join(output_dir, f"{phase_name}_stderr.txt")
            with open(stderr_path, 'w', encoding="utf-8") as f:
                f.write(stderr_str)
         
        # Save detailed metrics
        success = result["returncode"] == 0 
        metrics = {
            "phase_name": phase_name,
            "success": success,
            "return_code": result['returncode'],
            "character_count": len(stdout_str),
            "stderr_characters": len(stderr_str),
            "output_file": output_path,
            "timestamp": datetime.now().isoformat(),
            "api_usage": api_usage
        }
        metrics.update(stop_reason=result.get("stop_reason"), session_id=result.get("session_id"))
        
        metrics_path = os.path.join(output_dir, f"{phase_name}_metrics.json")
        with open(metrics_path, 'w', encoding="utf-8") as f:
            json.dump(metrics, f, indent=2)
        
        
        return {
            "success": success,
            "output": stdout_str,
            "stderr": stderr_str,
            "context_length": len(stdout_str),
            "metrics_file": metrics_path,
            "stop_reason": result.get("stop_reason")
        }
              
    async def _test_iteration_query(self, context_result: Dict, task,
                                   output_dir: str, iteration: int) -> IterationResult:
        """Extract query from context and test it automatically"""
        
        iteration_result = IterationResult(
            iteration_number=iteration,
            context_length=context_result.get("context_length", 0)
        )
        
        if not context_result["success"]:
            iteration_result.error = context_result.get("error", "Context execution failed")
            return iteration_result
        
        # The prompt specifies one exact file per iteration. Do not parse raw
        # JSONL tool commands or accept a directory/stale query as model output.
        expected_filename = f"{task.rule_id}-query-iter-{iteration}.ql"
        expected_path = Path(output_dir).resolve() / expected_filename
        if not expected_path.is_file():
            iteration_result.error = f"Query file not found. Expected: {expected_path}"
            return iteration_result
        query_path = str(expected_path)

        self.logger.info(f"Extracted query: {query_path}")
        
        iteration_result.query_path = query_path
        
        # Update metrics file with query information
        self._update_metrics_with_query(output_dir, iteration, query_path)
        
        try:
            # Test compilation and save output
            compilation_summary = await compile_query_once(query_path, self.logger)
            iteration_result.compilation_summary = compilation_summary
            
            # Save compilation results
            compilation_path = os.path.join(output_dir, f"compilation_iter_{iteration}.txt")
            with open(compilation_path, 'w', encoding="utf-8") as f:
                f.write(compilation_summary)
            self.logger.info(f"Saved compilation results: {compilation_path}")
            
            # If compilation successful, run on databases
            if "COMPILATION SUCCESS" in compilation_summary:
                iteration_result.compilation_successful = True
                
                try:
                    from .java_autochecker import run_task_evaluation
                except ImportError:
                    from java_autochecker import run_task_evaluation
                execution_summary, evaluation, execution_successful = await run_task_evaluation(
                    task=task, runner=run_query_with_evaluation_results,
                    query_path=query_path,
                    database_path=task.database_path,
                    annotations_path=task.annotations_path,
                    rule_id=task.rule_id,
                    iteration_number=iteration,
                    output_dir=output_dir,
                    logger=self.logger
                )
                iteration_result.execution_summary = execution_summary
                iteration_result.vulnerable_results = evaluation.get("num_results", 0)
                iteration_result.success = execution_successful
                iteration_result.vuln_eval_result = evaluation
                
                # Save execution results 
                execution_path = os.path.join(output_dir, f"execution_iter_{iteration}.txt")
                with open(execution_path, 'w', encoding="utf-8") as f:
                    f.write(execution_summary)
                self.logger.info(f"Saved execution results: {execution_path}") 
 
            else:
                iteration_result.error = "Compilation failed"
            
        except Exception as e:
            iteration_result.error = f"Testing failed: {str(e)}"
        
        return iteration_result
    
    def _is_iteration_successful(self, iteration_result: IterationResult) -> bool:
        """A rule succeeds after execution when it has no false positives or misses."""
        evaluation = iteration_result.vuln_eval_result
        success = bool(
            iteration_result.compilation_successful
            and iteration_result.success
            and evaluation
            and (evaluation["num_positive_samples"] > 0 or evaluation.get("case_count", 0) > 0)
            and evaluation["fp"] == 0
            and evaluation["fn"] == 0
            and evaluation["num_unmatched_results"] == 0
            and evaluation["num_unlocalizable_results"] == 0
        )
        self.logger.info(
            "Success check - compilation=%s execution=%s TP=%s FP=%s FN=%s TN=%s",
            iteration_result.compilation_successful,
            iteration_result.success,
            evaluation.get("tp", 0) if evaluation else 0,
            evaluation.get("fp", 0) if evaluation else 0,
            evaluation.get("fn", 0) if evaluation else 0,
            evaluation.get("tn", 0) if evaluation else 0,
        )
        return success
    

    def _generate_feedback(self, iteration_result: IterationResult, task) -> str:
        """Generate detailed, actionable feedback for next iteration"""

        feedback = [f"## Iteration {iteration_result.iteration_number} Results"]
        feedback.append("\n### Plan")
        if iteration_result.plan_status == "inherited":
            feedback.append("No valid new plan was provided; the previous plan is retained.")
        elif iteration_result.plan_status != "provided":
            feedback.append("No plan was recorded for this iteration.")
        feedback.append(iteration_result.plan or "Not available")

        # Always include the previous query contents for reference
        if iteration_result.query_path and os.path.exists(iteration_result.query_path):
            try:
                with open(iteration_result.query_path, 'r', encoding="utf-8") as f:
                    query_contents = f.read()
                feedback.append(f"\n## Previous Query (Iteration {iteration_result.iteration_number})")
                feedback.append("```ql")
                feedback.append(query_contents)
                feedback.append("```")
            except Exception as e:
                feedback.append(f"\nCould not read previous query: {e}")

        # Handle different error/result scenarios
        if iteration_result.error:
            feedback.append(f"\nError in iteration {iteration_result.iteration_number}: {iteration_result.error}")

            # Still include compilation details if available
            if iteration_result.compilation_summary:
                feedback.append("\n## Compilation Details")
                feedback.append(iteration_result.compilation_summary)

            # Still include execution details if available
            if iteration_result.execution_summary:
                feedback.append("\n## Execution Details")
                feedback.append(iteration_result.execution_summary)

        elif not iteration_result.compilation_summary:
            feedback.append(f"\nNo compilation attempted in iteration {iteration_result.iteration_number}")

        else:
            # Normal case - include compilation and execution summaries
            feedback.append("\n## Compilation Results")
            feedback.append(iteration_result.compilation_summary)

            if iteration_result.execution_summary:
                feedback.append("\n## Execution Results")
                feedback.append(iteration_result.execution_summary)

        # Add detailed evaluation-based feedback with SARIF analysis
        evaluation = iteration_result.vuln_eval_result

        if iteration_result.compilation_successful and iteration_result.success and evaluation:
            feedback.append("\n## Detailed Evaluation Analysis")

            tp = evaluation["tp"]
            fp = evaluation["fp"]
            fn = evaluation["fn"]
            tn = evaluation["tn"]

            # Coverage summary
            total_positive = tp + fn
            total_negative = tn + fp

            feedback.append(
                f"\n**Positive Sample Coverage**: {tp}/{total_positive}"
            )
            feedback.append(
                f"**Negative Sample Correctness**: {tn}/{total_negative}"
            )

            # Show successfully targeted positive samples
            if evaluation.get("matched_positive_samples"):
                feedback.append("\n**Successfully targeted positive samples:**")
                items = evaluation["matched_positive_samples"]

                for item in items[:5]:
                    feedback.append(
                        f"   - {json.dumps(item, ensure_ascii=False)}"
                    )

                if len(items) > 5:
                    feedback.append(f"   ... and {len(items) - 5} more")

            # Show missed positive samples
            if evaluation.get("missed_positive_samples"):
                feedback.append("\n**Missed positive samples (focus on these):**")
                items = evaluation["missed_positive_samples"]

                for item in items[:5]:
                    feedback.append(
                        f"   - {json.dumps(item, ensure_ascii=False)}"
                    )

                if len(items) > 5:
                    feedback.append(f"   ... and {len(items) - 5} more")

            # Show false positives in negative samples
            if evaluation.get("hit_negative_samples"):
                feedback.append("\n**False positives (hit negative samples):**")
                items = evaluation["hit_negative_samples"]

                for item in items[:5]:
                    feedback.append(
                        f"   - {json.dumps(item, ensure_ascii=False)}"
                    )

                if len(items) > 5:
                    feedback.append(f"   ... and {len(items) - 5} more")

            # Show unmatched query results
            if evaluation.get("unmatched_results"):
                feedback.append("\n**Unmatched query results:**")
                items = evaluation["unmatched_results"]

                for item in items[:5]:
                    feedback.append(
                        f"   - {json.dumps(item, ensure_ascii=False)}"
                    )

                if len(items) > 5:
                    feedback.append(f"   ... and {len(items) - 5} more")

            # Show unlocalizable results
            if evaluation.get("unlocalizable_results"):
                feedback.append("\n**Unlocalizable results:**")
                items = evaluation["unlocalizable_results"]

                for item in items[:5]:
                    feedback.append(
                        f"   - {json.dumps(item, ensure_ascii=False)}"
                    )

                if len(items) > 5:
                    feedback.append(f"   ... and {len(items) - 5} more")

            # Show duplicate positive results
            if evaluation.get("duplicate_positive_results"):
                feedback.append("\n**Duplicate positive results:**")
                items = evaluation["duplicate_positive_results"]

                for item in items[:5]:
                    feedback.append(
                        f"   - {json.dumps(item, ensure_ascii=False)}"
                    )

                if len(items) > 5:
                    feedback.append(f"   ... and {len(items) - 5} more")

            # Show repeated negative results
            if evaluation.get("repeated_negative_results"):
                feedback.append("\n**Repeated negative results:**")
                items = evaluation["repeated_negative_results"]

                for item in items[:5]:
                    feedback.append(
                        f"   - {json.dumps(item, ensure_ascii=False)}"
                    )

                if len(items) > 5:
                    feedback.append(f"   ... and {len(items) - 5} more")

            # Evaluation summary
            precision = tp / (tp + fp) if (tp + fp) else None
            recall = tp / (tp + fn) if (tp + fn) else None

            if precision is not None and recall is not None:
                f1 = (
                    2 * precision * recall / (precision + recall)
                    if precision + recall > 0
                    else 0.0
                )
            else:
                f1 = None

            def format_metric(value):
                return f"{value:.4f}" if value is not None else "N/A"

            feedback.append("\n**Evaluation Summary:**")
            feedback.append(f"- TP: {tp}")
            feedback.append(f"- FP: {fp}")
            feedback.append(f"- FN: {fn}")
            feedback.append(f"- TN: {tn}")
            feedback.append(f"- Precision: {format_metric(precision)}")
            feedback.append(f"- Recall: {format_metric(recall)}")
            feedback.append(f"- F1: {format_metric(f1)}")

            feedback.append(
                f"- Unmatched Results: "
                f"{len(evaluation.get('unmatched_results') or [])}"
            )
            feedback.append(
                f"- Unlocalizable Results: "
                f"{len(evaluation.get('unlocalizable_results') or [])}"
            )
            feedback.append(
                f"- Duplicate Positive Results: "
                f"{len(evaluation.get('duplicate_positive_results') or [])}"
            )
            feedback.append(
                f"- Repeated Negative Results: "
                f"{len(evaluation.get('repeated_negative_results') or [])}"
            )

        # Next steps
        feedback.append("\n## Next Steps")
        feedback.append(
            "We want to detect all positive samples "
            "and avoid false positives in negative or unannotated ranges!"
        )

        if not iteration_result.compilation_summary:
            feedback.append(
                "**Priority**: No compilation result is available. "
                "Resolve the reported error and generate or locate the query file "
                "before compiling it."
            )

        elif not iteration_result.compilation_successful:
            feedback.append(
                "**Priority**: Fix compilation errors in the query."
            )

        elif not iteration_result.success:
            feedback.append(
                "**Priority**: Query execution or evaluation failed. "
                "Resolve the reported error before assessing sample coverage."
            )

        elif evaluation:
            fn = evaluation["fn"]
            fp = evaluation["fp"]

            if evaluation["num_positive_samples"] == 0:
                feedback.append(
                    "**Priority**: No positive samples are available. "
                    "Check the annotations and current acceptance criteria "
                    "before determining success."
                )

            elif fn > 0 and fp > 0:
                feedback.append(
                    "**Priority**: Improve positive sample coverage "
                    "and reduce false positives. "
                    "Compare missed positive samples, false-positive results, "
                    "and successfully matched positive samples. "
                    "Determine whether query predicates should be relaxed, "
                    "tightened, or semantically corrected. "
                    "Preserve existing true positives and avoid introducing "
                    "new false positives."
                )

            elif fn > 0:
                feedback.append(
                    "**Priority**: Improve positive sample coverage. "
                    "Compare missed positive samples with successfully matched "
                    "positive samples. "
                    "Identify whether the missing matches require relaxing "
                    "overly restrictive predicates, covering additional code "
                    "patterns, or correcting query semantics. "
                    "Preserve existing true positives and avoid new false positives."
                )

            elif fp > 0:
                feedback.append(
                    "**Priority**: Reduce false positives. "
                    "Compare false-positive results with successfully matched "
                    "positive samples. "
                    "Identify whether incorrect matches require tightening "
                    "overly broad predicates or correcting query semantics. "
                    "Preserve existing true positives and avoid introducing "
                    "new false negatives."
                )

            elif (
                evaluation.get("unmatched_results")
                or evaluation.get("unlocalizable_results")
            ):
                feedback.append(
                    "**Priority**: Investigate unmatched or unlocalizable "
                    "query results before declaring complete success."
                )

            else:
                feedback.append(
                    "**Success**: The query satisfies the current "
                    "sample-level TP/FP/FN/TN evaluation."
                )

        else:
            feedback.append(
                "**Priority**: Evaluation is unavailable. "
                "Run the query evaluation before determining success."
            )

        return "\n".join(feedback)

    
    def _update_metrics_with_query(self, output_dir: str, iteration: int, query_path: str):
        """Update the phase 3 iteration metrics file with query information"""
        try:
            metrics_file = os.path.join(output_dir, f"phase3_iter_{iteration}_metrics.json")
            if os.path.exists(metrics_file):
                with open(metrics_file, 'r', encoding="utf-8") as f:
                    metrics = json.load(f)
                
                # Add query information
                metrics["query_file_path"] = query_path
                metrics["query_filename"] = os.path.basename(query_path) if query_path else None
                metrics["query_extracted"] = bool(query_path)
                
                # Save updated metrics
                with open(metrics_file, 'w', encoding="utf-8") as f:
                    json.dump(metrics, f, indent=2)
                
                self.logger.info(f"Updated metrics with query info: {metrics_file}")
        except Exception as e:
            self.logger.warning(f"Failed to update metrics with query info: {e}")
    
    def _create_cost_usage_summary(self, output_dir: str, rule_id: str):
        """Create comprehensive token usage and cost summary from actual API data"""
        try:
            summary_path = os.path.join(output_dir, "token_usage_summary.txt")
            
            # Collect all API usage data from metrics files
            phase2_usage = None
            phase1_usage = None
            phase3_iterations = []
            
            # Parse Phase 2 metrics
            phase2_metrics_path = os.path.join(output_dir, "phase2_metrics.json")
            if os.path.exists(phase2_metrics_path):
                with open(phase2_metrics_path, 'r', encoding="utf-8") as f:
                    phase2_metrics = json.load(f)
                    phase2_usage = phase2_metrics.get("api_usage", {})
                for batch_file in Path(output_dir).glob('phase2_*_metrics.json'):
                    usage = json.loads(batch_file.read_text(encoding='utf-8'))['api_usage']
                    for key, value in usage.items():
                        if isinstance(value, (int, float)):
                            phase2_usage[key] = phase2_usage.get(key, 0) + value
            
            # Parse Phase 1 metrics
            phase1_metrics_path = os.path.join(output_dir, "phase1_metrics.json")
            if os.path.exists(phase1_metrics_path):
                with open(phase1_metrics_path, 'r', encoding="utf-8") as f:
                    phase1_metrics = json.load(f)
                    phase1_usage = phase1_metrics.get("api_usage", {})

            # Parse all Phase 3 iteration metrics
            for i in range(1, 31):  # Max 30 iterations
                iter_metrics_path = os.path.join(output_dir, f"phase3_iter_{i}_metrics.json")
                if os.path.exists(iter_metrics_path):
                    with open(iter_metrics_path, 'r', encoding="utf-8") as f:
                        iter_metrics = json.load(f)
                        iter_usage = iter_metrics.get("api_usage", {})
                        if iter_usage.get("total_cost_usd", 0) > 0 or iter_usage.get("total_input_tokens", 0) > 0:
                            phase3_iterations.append((i, iter_usage))
            
            # Calculate totals
            total_cost = 0.0
            total_input_tokens = 0
            total_cache_creation = 0
            total_cache_read = 0
            total_output_tokens = 0
            
            for usage in [phase2_usage, phase1_usage] + [iter_data[1] for iter_data in phase3_iterations]:
                if usage:
                    total_cost += usage.get("total_cost_usd", 0)
                    total_input_tokens += usage.get("total_input_tokens", 0)
                    total_cache_creation += usage.get("total_cache_creation_tokens", 0)
                    total_cache_read += usage.get("total_cache_read_tokens", 0)
                    total_output_tokens += usage.get("total_output_tokens", 0)
            
            # Create summary report
            with open(summary_path, 'w', encoding="utf-8") as f:
                f.write(f"# Token Usage Summary for {rule_id}\n\n")
                f.write(f"**Total Cost**: ${total_cost:.6f}\n")
                f.write(f"**Total Input Tokens**: {total_input_tokens:,}\n") 
                f.write(f"**Total Cache Creation Tokens**: {total_cache_creation:,}\n")
                f.write(f"**Total Cache Read Tokens**: {total_cache_read:,}\n")
                f.write(f"**Total Output Tokens**: {total_output_tokens:,}\n")
                f.write(f"**Effective Total Tokens**: {total_input_tokens + total_cache_creation + total_cache_read + total_output_tokens:,}\n\n")
                
                # Phase breakdown
                f.write("## Breakdown by Phase:\n")
                if phase2_usage:
                    f.write(f"- **Phase 2**: ${phase2_usage.get('total_cost_usd', 0):.6f} ({phase2_usage.get('total_input_tokens', 0) + phase2_usage.get('total_cache_read_tokens', 0) + phase2_usage.get('total_output_tokens', 0):,} tokens)\n")
                if phase1_usage:
                    f.write(f"- **Phase 1**: ${phase1_usage.get('total_cost_usd', 0):.6f} ({phase1_usage.get('total_input_tokens', 0) + phase1_usage.get('total_cache_read_tokens', 0) + phase1_usage.get('total_output_tokens', 0):,} tokens)\n")
                
                f.write(f"- **Phase 3 Iterations ({len(phase3_iterations)} iterations)**:\n")
                for iter_num, iter_usage in phase3_iterations:
                    iter_total_tokens = iter_usage.get('total_input_tokens', 0) + iter_usage.get('total_cache_read_tokens', 0) + iter_usage.get('total_output_tokens', 0)
                    f.write(f"  - Iteration {iter_num}: ${iter_usage.get('total_cost_usd', 0):.6f} ({iter_total_tokens:,} tokens)\n")
                
                f.write(f"\n## Summary Statistics:\n")
                f.write(f"- Total phases completed: {1 + (1 if phase1_usage else 0) + len(phase3_iterations)}\n")
                f.write(f"- Phase 3 iterations: {len(phase3_iterations)}\n")
                avg_iter_cost = (sum(iter_usage.get('total_cost_usd', 0) for _, iter_usage in phase3_iterations) / len(phase3_iterations)) if phase3_iterations else 0
                f.write(f"- Average cost per Phase 3 iteration: ${avg_iter_cost:.6f}\n")

            
            self.logger.info(f"Created comprehensive cost summary: {summary_path}")
            self.logger.info(f"Total actual cost: ${total_cost:.6f} across {1 + (1 if phase1_usage else 0) + len(phase3_iterations)} phases")
            
        except Exception as e:
            self.logger.error(f"Failed to create cost usage summary: {e}")
     
    def _create_refinement_prompt(self, task, previous_feedback: str,
                                 iteration: int, collection_name: str,
                                 previous_query: str = "", phase2_output: str = "",
                                 ast_output: str = "", history_context: str = "") -> str:
        """Create refinement prompt with the available iteration context."""
        return self.backend.create_refinement_prompt(
            task, previous_feedback, iteration, collection_name,
            previous_query=previous_query, phase2_output=phase2_output,
            ast_output=ast_output, history_context=history_context)
    
    def _save_metadata(self, task, result: Dict, start_time: datetime,
                      end_time: datetime, use_cache: bool, collection_name: str):
        """Save comprehensive iteration metadata with real API token usage"""
        
        # Calculate actual token usage from API data in metrics files
        output_dir = result["output_dir"]
        total_cost = 0.0
        total_input_tokens = 0
        total_cache_creation_tokens = 0
        total_cache_read_tokens = 0
        total_output_tokens = 0
        phase_tokens = {}
        
        # Parse actual API usage from metrics files
        for file_name in os.listdir(output_dir):
            if file_name.endswith("_metrics.json"):
                file_path = os.path.join(output_dir, file_name)
                try:
                    with open(file_path, 'r', encoding="utf-8") as f:
                        metrics = json.load(f)
                        api_usage = metrics.get("api_usage", {})
                        
                    if api_usage and (api_usage.get("total_cost_usd", 0) > 0 or api_usage.get("total_input_tokens", 0) > 0):
                        # Extract real API usage data
                        phase_cost = api_usage.get("total_cost_usd", 0)
                        phase_input = api_usage.get("total_input_tokens", 0)
                        phase_cache_creation = api_usage.get("total_cache_creation_tokens", 0)
                        phase_cache_read = api_usage.get("total_cache_read_tokens", 0)
                        phase_output = api_usage.get("total_output_tokens", 0)
                        phase_total_tokens = phase_input + phase_cache_creation + phase_cache_read + phase_output
                        
                        # Accumulate totals
                        total_cost += phase_cost
                        total_input_tokens += phase_input
                        total_cache_creation_tokens += phase_cache_creation
                        total_cache_read_tokens += phase_cache_read
                        total_output_tokens += phase_output
                        
                        # Store phase breakdown
                        phase_tokens[file_name] = {
                            "cost_usd": phase_cost,
                            "input_tokens": phase_input,
                            "cache_creation_tokens": phase_cache_creation,
                            "cache_read_tokens": phase_cache_read,
                            "output_tokens": phase_output,
                            "total_tokens": phase_total_tokens
                        }
                    else:
                        phase_tokens[file_name] = {
                            "cost_usd": 0.0,
                            "note": "character_estimate_fallback"
                        }
                        
                except Exception as e:
                    self.logger.warning(f"Failed to parse API usage from {file_name}: {e}")
        
        total_effective_tokens = total_input_tokens + total_cache_creation_tokens + total_cache_read_tokens + total_output_tokens
        
        metadata = {
            "use_codeql_compile_mcp": getattr(self.backend, "use_codeql_compile_mcp", False),
            "compile_mcp_max_calls": 5,
            "compile_mcp_timeout_seconds": 90,
            "analysis_metadata": {
                "workflow_schema_version": 2,
                "phase_roles": {"1": "ast_extraction", "2": "query_planning", "3": "query_refinement"},
                "approach": "iterative_context_windows",
                "rule_id": task.rule_id,
                "total_iterations": result["total_iterations"],
                "success": result["success"],
                "duration_seconds": (end_time - start_time).total_seconds(),
                "collection_name": collection_name,
                "api_usage_summary": {
                    "total_cost_usd": total_cost,
                    "total_input_tokens": total_input_tokens,
                    "total_cache_creation_tokens": total_cache_creation_tokens,
                    "total_cache_read_tokens": total_cache_read_tokens,
                    "total_output_tokens": total_output_tokens,
                    "total_effective_tokens": total_effective_tokens
                },
                # Backward compatibility (deprecated)
                "total_estimated_tokens": int(total_effective_tokens),
                "token_breakdown_by_phase": phase_tokens,
                "iterations": [
                    {
                        "iteration": ir.iteration_number,
                        "query_path": ir.query_path,
                        "success": ir.success,
                        "vulnerable_results": ir.vulnerable_results,
                        "compilation_successful": ir.compilation_successful,
                        "context_length": ir.context_length,
                        "plan": ir.plan,
                        "plan_status": ir.plan_status,
                        "compilation_summary": ir.compilation_summary,
                        "execution_summary": ir.execution_summary,
                        "error": ir.error
                    }
                    for ir in self.iteration_results
                ]
            },
            "file_inventory": {
                "all_outputs": [f for f in os.listdir(output_dir) if f.endswith(('.txt', '.json', '.ql', '.csv', '.bqrs'))],
                "agent_outputs": [f for f in os.listdir(output_dir) if f.endswith('_output.txt')],
                "metrics_files": [f for f in os.listdir(output_dir) if f.endswith('_metrics.json')],
                "query_files": [f for f in os.listdir(output_dir) if f.endswith('.ql')],
                "result_files": [f for f in os.listdir(output_dir) if f.endswith(('.csv', '.bqrs'))]
            }
        }
        
        metadata_path = os.path.join(output_dir, "iterative_metadata.json")
        with open(metadata_path, 'w', encoding="utf-8") as f:
            json.dump(metadata, f, indent=2)
        
        self.logger.info(f"Saved metadata: {metadata_path}")
        self.logger.info(f"Real API cost: ${total_cost:.6f}")
        self.logger.info(f"Total effective tokens: {total_effective_tokens:,} (input: {total_input_tokens:,}, cache: {total_cache_read_tokens:,}, output: {total_output_tokens:,})")
        self.logger.info(f"Completed {result['total_iterations']} iterations")


class QLAgentIterativeCLI:
    def __init__(self, working_dir: str = None, agent_type: str = "codex", model: str = "sonnet-4",
                 ablation_mode: str = "full", use_codeql_compile_mcp: bool = True):
        self.agent = QLAgentIterative(working_dir, agent_type=agent_type, model=model,
                                      ablation_mode=ablation_mode, use_codeql_compile_mcp=use_codeql_compile_mcp)
    
    async def analyze_task(self, task_path: str, output_dir: str = None,
                           max_iteration: int = 5,
                           cache_phase_output: bool = True,
                           model: str = "sonnet-4",
                           resume_results_dir: str = None,
                           resume_after_iteration: int = None) -> bool:
        task_file = Path(task_path).resolve()
        data = json.loads(task_file.read_text(encoding="utf-8"))
        if data.get("schema_version") != 1 or data.get("language") not in ("python", "java"):
            raise ValueError("Expected task schema_version=1 and language=python/java")
        task_root = task_file.parent
        task = SimpleNamespace(
            language=data["language"],
            cases=data.get("cases", []),
            task_root=str(task_root),
            rule_id=data["rule_id"],
            description=data["description"],
            source_dir=str((task_root / data["source_dir"]).resolve()),
            database_path=str((task_root / data["database_dir"]).resolve()),
            annotations_path=str((task_root / data["annotations_file"]).resolve()),
            output_dir=output_dir or "output",
            working_dir=None,
            max_iteration=max_iteration,
            model=model,
            ql_metaop_catalog_path=(
                str((task_root / data["ql_metaop_catalog_path"]).resolve())
                if data.get("ql_metaop_catalog_path") else None
            ),
            guides_collection=data.get("guides_collection"),
            reference_collection=data.get("reference_collection"),
            python_stdlib_collection=data.get("python_stdlib_collection"),
            catalog_collection=data.get("catalog_collection"),
            local_queries_collection=data.get("local_queries_collection"),
            qll_collection=data.get("qll_collection"),
            metaop_collection=data.get("metaop_collection"),
            resume_results_dir=resume_results_dir,
            resume_after_iteration=resume_after_iteration,
            task_manifest_sha256=file_hash(task_file),
        )

        print("Starting iterative rule analysis")
        print(f"Rule ID: {task.rule_id}")
        print(f"Max iterations: {max_iteration if max_iteration > 0 else 'until success'}")
        print(f"Model: {model}")
        
        result = await self.agent.run_iterative_analysis(task, use_cache=cache_phase_output)
        
        if result["success"]:
            print("Iterative analysis completed successfully!")
            print(f"Results: {result.get('output_dir')}")
            print(f"Total iterations: {result['total_iterations']}")
            if result.get("final_query"):
                print(f"Final query: {result['final_query']}")
        else:
            print("Iterative analysis failed!")
            print(f"Error: {result.get('error')}")
            print(f"Completed iterations: {result.get('total_iterations', 0)}")
        summary_dir = Path(result.get("analysis_dir") or output_dir or "output")
        summary_dir.mkdir(parents=True, exist_ok=True)
        (summary_dir / "run_status.json").write_text(json.dumps({
            "rule_id": task.rule_id, "mode": self.agent.backend.ablation_mode,
            "planning_only": bool(result.get('planning_only')),
            "success": bool(result["success"]), "error": result.get("error"),
            "output_dir": result.get("output_dir"),
            "total_iterations": result.get("total_iterations", 0),
            "final_query": result.get("final_query"),
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        return bool(result["success"])


async def main():
    """Main CLI interface"""
    parser = argparse.ArgumentParser(
        description="QLCoder Agent",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument("--task", required=True, help="Path to a prepared rule task.json")
    parser.add_argument("--output-dir", default="output", help="Output directory")
    parser.add_argument("--max-iteration", default=5, type=int,
                        help="Max iterations; 0 continues until success")
    parser.add_argument("--cache-phase-output", action="store_true", default=True)
    parser.add_argument("--no-cache-phase-output", dest="cache_phase_output", action="store_false")
    parser.add_argument("--model", default="gpt-5.6-luna",
                        help="Model ID supported by the configured agent/provider")
    parser.add_argument("--agent", default="codex", choices=["claude", "gemini", "codex", "pi"],
                        help="Agent backend to use")
    parser.add_argument("--resume-results-dir", help="Resume Pi from a completed workflow checkpoint")
    parser.add_argument("--resume-after-iteration", type=int, default=None,
                        help="Optional assertion of the checkpoint iteration (0 means planning completed)")
    parser.add_argument("--ablation-mode", default="full",
                        choices=ABLATION_MODES,
                        help="Ablation mode (default: full)")

    parser.add_argument("--use-codeql-compile-mcp", action="store_true",
                        default=True, help=argparse.SUPPRESS)
    parser.add_argument("--no-codeql-compile-mcp", dest="use_codeql_compile_mcp",
                        action="store_false", help="Disable agent-side compile MCP (Pi day 2)")
    args = parser.parse_args()

    cli = QLAgentIterativeCLI(agent_type=args.agent, model=args.model,
                              ablation_mode=args.ablation_mode,
                              use_codeql_compile_mcp=args.use_codeql_compile_mcp)
    success = await cli.analyze_task(
        task_path=args.task,
        output_dir=args.output_dir,
        max_iteration=args.max_iteration,
        cache_phase_output=args.cache_phase_output,
        model=args.model,
        resume_results_dir=args.resume_results_dir,
        resume_after_iteration=args.resume_after_iteration,
    )

    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
