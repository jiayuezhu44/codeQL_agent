"""Shared query workflow prompts, independent of agent transport."""
import os
from typing import Dict
from . import codex_prompt_my6 as prompts


class QueryPromptMixin:
    def _catalog_mode(self) -> str:
        return getattr(self, "catalog_mode", "compact")

    def _prompt_mode(self) -> str:
        if self.ablation_mode in ("no_tools", "no_rag", "no_rag_no_feedback", "no_docs"):
            return "no_rag"
        if self.ablation_mode.startswith("rag_whole"):
            return "rag_whole"
        return "rag_atomic"

    def _include_ql(self):
        return '_noql' not in self.ablation_mode

    def _include_metaops(self) -> bool:
        return "_no_metaop" not in self.ablation_mode

    def _use_codeql_mcp(self) -> bool:
        return self.ablation_mode.endswith("_mcp")

    @staticmethod
    def _task_setting(task, name: str, env_name: str, default: str = "") -> str:
        value = task.get(name) if isinstance(task, dict) else getattr(task, name, None)
        return str(value) if value not in (None, "") else os.environ.get(env_name, default)

    def _prompt_settings(self, task) -> Dict[str, str]:
        cwe_collection = (
            task.get("cwe_collection", "")
            if isinstance(task, dict)
            else getattr(task, "cwe_collection", "")
        )
        cve_collection = (
            task.get("cve_collection", "")
            if isinstance(task, dict)
            else getattr(task, "cve_collection", "")
        )
        settings = {
            "guides_collection": self._task_setting(
                task, "guides_collection", "CODEQL_GUIDES_COLLECTION", "codeql_language_guides"),
            "reference_collection": self._task_setting(
                task, "reference_collection", "CODEQL_REFERENCE_COLLECTION", "codeql_ql_reference"),
            "python_stdlib_collection": self._task_setting(
                task, "python_stdlib_collection", "CODEQL_PYTHON_STDLIB_COLLECTION", "codeql_python_stdlib"),
            "local_queries_collection": self._task_setting(
                task, "local_queries_collection", "CODEQL_LOCAL_QUERIES_COLLECTION", "codeql_local_queries"),
            "catalog_collection": self._task_setting(
                task, "catalog_collection", "CODEQL_CATALOG_COLLECTION", "codeql_ql_metaop_catalog"),
            "qll_collection": self._task_setting(
                task, "qll_collection", "CODEQL_QLL_COLLECTION", ""),
            "metaop_collection": self._task_setting(
                task, "metaop_collection", "CODEQL_METAOP_COLLECTION", "codeql_python_metaops")
                if self._include_metaops() else "",
            # CWE knowledge is opt-in per task. Only the QLCoder adapter sets it.
            "cwe_collection": str(cwe_collection or ""),
            # NIST CVE metadata is also opt-in and scoped to QLCoder tasks.
            "cve_collection": str(cve_collection or ""),
        }
        if self._include_metaops() and not settings["metaop_collection"].strip():
            raise ValueError(
                "MetaOp is enabled, but no MetaOp implementation collection "
                "is configured. Set CODEQL_METAOP_COLLECTION or disable MetaOp."
            )
        if self._catalog_mode() == 'two-stage' and not self._include_metaops():
            settings['catalog_collection'] = ''
        return settings

    def create_phase2_prompt(self, task) -> str:

        mode = self._prompt_mode()
        settings = self._prompt_settings(task)
        if mode == "no_rag":
            return prompts.phase2_no_rag(task)
        if mode == "rag_whole":
            return prompts.phase2_with_rag_whole(
                task,
                guides_collection=settings["guides_collection"],
                reference_collection=settings["reference_collection"],
                local_queries_collection=settings["local_queries_collection"],
                metaop_collection=settings["metaop_collection"],
                include_metaops=self._include_metaops(),
                include_ql=self._include_ql(),
                cwe_collection=settings["cwe_collection"],
                cve_collection=settings["cve_collection"],
            )
        return prompts.phase2_with_rag_atomic(
            task,
            guides_collection=settings["guides_collection"],
            reference_collection=settings["reference_collection"],
            catalog_collection=settings["catalog_collection"],
            catalog_mode=self._catalog_mode(),
            local_queries_collection=settings['local_queries_collection'],
            include_metaops=self._include_metaops(),
            cwe_collection=settings["cwe_collection"],
            cve_collection=settings["cve_collection"],
        )

    def create_phase3_initial_prompt(self, task, use_cache: bool,
                                     collection_name: str, phase2_output: str = "",
                                     ast_output: str = "",
                                     include_dataflow_skeleton: bool = False) -> str:

        mode = self._prompt_mode()
        settings = self._prompt_settings(task)
        if mode == "no_rag":
            ast_context = "" if self.ablation_mode == "no_rag_no_feedback" else ast_output
            return prompts.phase3_no_rag(
                task, phase2_output=phase2_output, ast_output=ast_context,
                include_dataflow_skeleton=include_dataflow_skeleton,
                include_ast=self.ablation_mode != "no_rag_no_feedback",
                use_codeql_compile_mcp=self.use_codeql_compile_mcp)
        common = dict(
            use_codeql_mcp=self._use_codeql_mcp(),
            use_codeql_compile_mcp=self.use_codeql_compile_mcp,
            phase2_output=phase2_output,
            ast_output=ast_output,
            include_dataflow_skeleton=include_dataflow_skeleton,
            qll_collection=settings["qll_collection"],
            local_queries_collection=settings["local_queries_collection"],
            metaop_collection=settings["metaop_collection"],
            include_metaops=self._include_metaops(),
            python_stdlib_collection=settings["python_stdlib_collection"],
            guides_collection=settings["guides_collection"],
            reference_collection=settings["reference_collection"],
            cwe_collection=settings["cwe_collection"],
            cve_collection=settings["cve_collection"],
        )
        if mode == "rag_whole":
            return prompts.phase3_with_rag_whole(task, include_ql=self._include_ql(), **common)
        # Phase 3 uses the Phase 2 selections, not the complete catalog.
        return prompts.phase3_with_rag_atomic(
            task, catalog_collection=settings["catalog_collection"],
            catalog_mode=self._catalog_mode(), **common)

    def create_refinement_prompt(self, task, previous_feedback: str,
                                 iteration: int, collection_name: str,
                                 previous_query: str = "", phase2_output: str = "",
                                 ast_output: str = "",
                                 enable_catalog_rematch: bool = False,
                                 history_context: str = "") -> str:

        mode = self._prompt_mode()
        settings = self._prompt_settings(task)
        if self.ablation_mode == "no_rag_no_feedback":
            return prompts.refinement_no_rag_no_feedback(
                task, iteration, previous_query=previous_query,
                phase2_output=phase2_output, use_codeql_compile_mcp=self.use_codeql_compile_mcp)
        if mode == "no_rag":
            return prompts.refinement_no_rag(
                task, previous_feedback, iteration,
                previous_query=previous_query, phase2_output=phase2_output,
                ast_output=ast_output, history_context=history_context,
                use_codeql_compile_mcp=self.use_codeql_compile_mcp)
        common = dict(
            use_codeql_mcp=self._use_codeql_mcp(),
            use_codeql_compile_mcp=self.use_codeql_compile_mcp,
            previous_query=previous_query,
            phase2_output=phase2_output,
            ast_output=ast_output,
            collection_name=collection_name or "",
            history_context=history_context,
            qll_collection=settings["qll_collection"],
            local_queries_collection=settings["local_queries_collection"],
            metaop_collection=settings["metaop_collection"],
            include_metaops=self._include_metaops(),
            python_stdlib_collection=settings["python_stdlib_collection"],
            guides_collection=settings["guides_collection"],
            reference_collection=settings["reference_collection"],
            cwe_collection=settings["cwe_collection"],
            cve_collection=settings["cve_collection"],
        )
        if mode == "rag_whole":
            return prompts.refinement_with_rag_whole(
                task, previous_feedback, iteration, include_ql=self._include_ql(), **common)
        # Retry does not load/inject the complete catalog unless rematch is requested.
        extra = {"catalog_collection": settings["catalog_collection"],
                 "catalog_mode": self._catalog_mode()}
        if enable_catalog_rematch and settings['catalog_collection']:
            extra["enable_catalog_rematch"] = True
        return prompts.refinement_with_rag_atomic(
            task, previous_feedback, iteration, **common, **extra)
