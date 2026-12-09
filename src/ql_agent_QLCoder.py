"""QLCoder specialization of the existing iterative workflow; no original edits."""
import json
from pathlib import Path

from .adapter_QLCoder import prepare_ast, ast_instructions, evaluate_pair
from .agent_backends.codex_backend_QLCoder import CodexBackendQLCoder
from .data_types import IterationResult
from .ql_agent import QLAgentIterative
from .query_subagents_evaluation import compile_query_once


class QLAgentQLCoder(QLAgentIterative):
    def __init__(self, **kwargs):
        """Reuse workflow state and replace only the Codex backend extension."""
        super().__init__(**kwargs)
        self.backend = CodexBackendQLCoder(
            self.backend.model, self.logger, ablation_mode=self.backend.ablation_mode,
            use_codeql_compile_mcp=self.backend.use_codeql_compile_mcp)

    async def _run_setup_phases(self, task, config_path, output_dir, use_cache, collection_name):
        """Extract/cache dual AST and plan from diff, without injecting whole files."""
        summary = await prepare_ast(task, output_dir, self.logger)
        self.ast_context_QLCoder = ast_instructions(task, summary)
        phase1 = dict(success=True, output=json.dumps(summary), output_files={})
        prompt = self.backend.create_phase2_prompt(task)
        prompt += (
            "\n\nInfer the vulnerable behavior and repair condition from the diff. "
            "Deleted lines refer to the vulnerable revision; added lines refer to "
            "the fixed revision. A diff is not itself a complete positive/negative "
            "program. Identify relevant sources, sinks and guards if applicable. "
            "Do not read full repository sources or evaluation labels. "
            "The final query must detect the vulnerable behavior.\n")
        Path(output_dir, "planning_context_QLCoder.txt").write_text(prompt, encoding="utf-8")
        phase2 = await self._execute_single_context_window(
            config_path, prompt, output_dir, task, 2, "phase2")
        if not phase2["success"]:
            raise RuntimeError("Phase 2 failed; see phase2 logs")
        return phase1, phase2

    async def _run_iterative_phase3(self, task, config_path, output_dir, use_cache,
                                    collection_name, phase2_output="", ast_context="",
                                    include_dataflow_skeleton=False):
        """Supply dual-AST retrieval instructions to the existing synthesis/retry loop."""
        context = self.ast_context_QLCoder + (
            "\nThe same query is evaluated on both full databases. Success means "
            "hitting a labeled target method in the vulnerable version and no "
            "labeled target method in the fixed version. Other alerts are reported "
            "but are not this benchmark's stopping criterion. Do not read full "
            "repository sources or fix_info.csv; use diff, local AST and feedback.")
        return await super()._run_iterative_phase3(
            task, config_path, output_dir, use_cache, collection_name,
            phase2_output=phase2_output, ast_context=context,
            include_dataflow_skeleton=include_dataflow_skeleton)

    async def _test_iteration_query(self, context_result, task, output_dir, iteration):
        """Compile the expected query, evaluate both DBs and persist paired results."""
        result = IterationResult(iteration, context_length=context_result.get("context_length", 0))
        query = Path(output_dir) / f"{task.rule_id}-query-iter-{iteration}.ql"
        try:
            if not context_result["success"]:
                raise RuntimeError(context_result.get("error", "Codex execution failed"))
            if not query.is_file():
                raise FileNotFoundError(f"Query file not found: {query}")
            result.query_path = str(query)
            self._update_metrics_with_query(output_dir, iteration, str(query))
            result.compilation_summary = await compile_query_once(str(query), self.logger)
            Path(output_dir, f"compilation_iter_{iteration}.txt").write_text(
                result.compilation_summary, encoding="utf-8")
            result.compilation_successful = "COMPILATION SUCCESS" in result.compilation_summary
            if not result.compilation_successful:
                raise RuntimeError("Compilation failed")
            evaluations = await evaluate_pair(task, str(query), output_dir, iteration, self.logger)
            result.vuln_eval_result = evaluations
            result.vulnerable_results = evaluations["vulnerable"]["num_results"]
            result.success = True  # Execution completed; semantic success is checked below.
            result.execution_summary = json.dumps(evaluations, ensure_ascii=False, indent=2)
            Path(output_dir, f"evaluation_iter_{iteration}_QLCoder.json").write_text(
                result.execution_summary, encoding="utf-8")
        except Exception as exc:
            result.error = str(exc)
        return result

    def _is_iteration_successful(self, result):
        """Apply QLCoder's vulnerable-hit/fixed-no-hit method-level criterion."""
        pair = result.vuln_eval_result or {}
        return bool(result.compilation_successful and result.success and not result.error
                    and pair.get("vulnerable", {}).get("num_tp_results_method", 0) > 0
                    and pair.get("fixed", {}).get("recall_method") is False)

    def _generate_feedback(self, result, task):
        """Feed back the previous query, plan, compile output and both evaluations."""
        query = Path(result.query_path).read_text(encoding="utf-8") if result.query_path else ""
        successful = self._is_iteration_successful(result)
        pair = result.vuln_eval_result or {}
        vulnerable = pair.get("vulnerable")
        fixed = pair.get("fixed")
        if successful:
            next_step = "Success: the paired-database stopping criterion is satisfied."
        elif not result.compilation_successful:
            if result.compilation_summary:
                next_step = "Priority: fix the compilation errors shown above."
            else:
                next_step = "Priority: inspect the reported error; no compilation result is available."
        elif result.error or not result.success or vulnerable is None or fixed is None:
            next_step = "Priority: resolve the execution or evaluation error before revising the query."
        elif vulnerable.get("recall_file") is False:
            next_step = "Priority: review file targeting; the query missed all labeled files in the vulnerable version."
        elif vulnerable.get("recall_method") is False:
            next_step = "Priority: review method targeting; the query reached a labeled file but missed all labeled methods."
        elif fixed.get("recall_method") is True:
            next_step = "Priority: preserve the vulnerable-side target hit and exclude the repaired behavior."
        else:
            next_step = "Priority: inspect the paired evaluation; the stopping criterion was not satisfied."
        return (f"## Iteration {result.iteration_number}\n## Plan\n{result.plan}\n"
                f"## Previous query\n```ql\n{query}\n```\n"
                f"## Compilation\n{result.compilation_summary or 'Not run'}\n"
                f"## Paired evaluation\n{result.execution_summary or 'Not run'}\n"
                f"Error: {result.error or 'None'}\n"
                f"QLCoder success: {successful}\n"
                "Refine semantic conditions using both revisions; never hard-code label locations.\n\n"
                f"## Next Steps\n{next_step}")
