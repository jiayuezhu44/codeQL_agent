import tempfile
import asyncio
import json
import os
import re
import shutil
import signal
import subprocess
import time
import tomllib
import sys
from pathlib import Path
from typing import Dict, List, Optional

from . import AgentBackend
from config import CHROMA_AUTH_TOKEN, CHROMA_HOST, CHROMA_PORT, CHROMA_DB_PATH, CODEQL_LSP_MCP_PATH, CODEQL_PATH
from . import codex_prompt_my6 as prompts


# Ablation modes that skip Chroma MCP setup
_NO_CHROMA_MODES = ("no_tools", "no_rag", "no_rag_no_feedback")
# Ablation modes that skip CodeQL LSP MCP setup
_NO_LSP_MODES = ("no_tools", "no_rag", "no_rag_no_feedback", "rag_atomic", "rag_whole", "rag_atomic_no_metaop", "rag_whole_no_metaop")

MODELS = {
    "gpt-5": "gpt-5",
}

#切行
def _jsonl_iter_bytes(byte_chunks: List[bytes]):
    """Buffer partial lines and yield complete JSONL lines."""
    buf = bytearray()
    for chunk in byte_chunks:
        if not chunk:
            continue
        buf.extend(chunk)
        while True:
            nl = buf.find(b"\n")
            if nl == -1:
                break
            line = bytes(buf[:nl])
            del buf[: nl + 1]
            yield line
    if buf:
        yield bytes(buf)

#解行
def _parse_json_maybe(line) -> Optional[dict]:
    if isinstance(line, (bytes, bytearray)):
        s = line.decode("utf-8", errors="replace").strip()
    else:
        s = str(line).strip()
    if not s:
        return None
    try:
        return json.loads(s)
    except json.JSONDecodeError:
        return {"_raw": s}


class CodexBackend(AgentBackend):

    def __init__(self, model: str, logger, ablation_mode: str = "full",
                 model_reasoning_effort: Optional[str] = None, use_codeql_compile_mcp: bool = True):
        super().__init__(model, logger, ablation_mode=ablation_mode)
        self.cli_path = os.environ.get(
            "CODEX_PATH", shutil.which("codex") or "codex"
        )
        if os.name == "nt" and not self.cli_path.lower().endswith(".exe"):
            shim = Path(self.cli_path)
            candidates = list((shim.parent / "node_modules" / "@openai" / "codex").glob(
                "**/bin/codex.exe"))
            if candidates:
                self.cli_path = str(candidates[0])
        self.use_codeql_compile_mcp = use_codeql_compile_mcp
        self.model_reasoning_effort = model_reasoning_effort
        self.config_args = []

    def get_tool_prefix(self) -> str:
        return ""

    def get_codeql_tool_prefix(self) -> str:
        return ""

    @staticmethod
    def extract_text_output(stdout: str) -> str:
        """Extract assistant text from Codex JSONL output (agent_message frames)."""
        parts = []
        for line in stdout.splitlines():
            obj = _parse_json_maybe(line)
            if not obj or "_raw" in obj:
                continue
            # Format 1: {"msg": {"type": "agent_message", "message": "..."}}
            msg = obj.get("msg", {})
            if msg.get("type") == "agent_message":
                text = (msg.get("message", "") or "").strip()
                if text:
                    parts.append(text)
                continue
            # Format 2: {"type": "item.completed", "item": {"type": "agent_message", "text": "..."}}
            item = obj.get("item", {})
            if item.get("type") == "agent_message":
                text = (item.get("text", "") or "").strip()
                if text:
                    parts.append(text)
        result = "\n".join(parts)
        return result if result else stdout.strip()

    def parse_usage(self, stdout: str) -> Dict:
        usage = {
            "total_cost_usd": 0.0,
            "total_input_tokens": 0,
            "total_cache_creation_tokens": 0,
            "total_cache_read_tokens": 0,
            "total_output_tokens": 0,
            "total_reasoning_tokens": 0,
            "sessions_count": 0,
            "parsing_errors": [],
        }
        try:
            for line in stdout.splitlines():
                obj = _parse_json_maybe(line)
                if not obj or "_raw" in obj:
                    continue
                msg = obj.get("msg", {})
                if msg.get("type") == "token_count":
                    usage["sessions_count"] += 1
                    usage["total_input_tokens"] += int(msg.get("input_tokens", 0))
                    usage["total_output_tokens"] += int(msg.get("output_tokens", 0))
                    usage["total_reasoning_tokens"] += int(
                        msg.get("reasoning_output_tokens", 0)
                    )
            if usage["sessions_count"] > 0:
                self.logger.info(
                    f"Parsed Codex usage: {usage['sessions_count']} token_count frames, "
                    f"input={usage['total_input_tokens']}, "
                    f"output={usage['total_output_tokens']}, "
                    f"reasoning={usage['total_reasoning_tokens']}"
                )
            else:
                self.logger.warning("No Codex token_count frames found in output")
        except Exception as e:
            usage["parsing_errors"].append(f"Failed to parse Codex usage: {e}")
        return usage

    def setup_workspace(self, output_dir: str, task) -> Optional[str]:
        """Prepare invocation-local configuration; never overwrite user settings."""
        self.output_dir = output_dir
        self.experiment_output_root = str(Path(os.environ.get('EXPERIMENT_OUTPUT_ROOT', task.output_dir)).resolve())
        self.knowledge_settings = self._prompt_settings(task)
        if self.ablation_mode in _NO_CHROMA_MODES:
            self.logger.info(f"Ablation mode '{self.ablation_mode}': skipping MCP setup")
            self._write_codex_config(include_chroma=False, include_codeql=False)
            return None

        include_codeql = self.ablation_mode not in _NO_LSP_MODES
        if not include_codeql:
            self.logger.info(
                f"Ablation mode '{self.ablation_mode}': skipping CodeQL LSP MCP setup"
            )

        self._write_codex_config(include_chroma=True, include_codeql=include_codeql)
        return None

    async def execute_prompt(
        self,
        prompt: str,
        env: dict,
        cwd: str,
        phase_name: str,
    ) -> Dict:
        """Execute a single Codex context window via JSONL streaming."""
        self._configure_phase_tools(phase_name)
        model_id = MODELS.get(self.model, self.model)

        cmd = [
            self.cli_path, "exec",
            "--ignore-user-config", "--skip-git-repo-check",
            *self.config_args,
            "--json",
            "-m", model_id,
            "-",
        ]
        if "--dangerously-bypass-approvals-and-sandbox" in cmd:
            raise RuntimeError("Codex sandbox bypass is incompatible with experiment isolation")

        stdout_chunks: List[bytes] = []
        stderr_chunks: List[bytes] = []
        usage_acc = {
            "sessions_count": 0,
            "total_input_tokens": 0,
            "total_output_tokens": 0,
            "total_reasoning_tokens": 0,
        }

        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                env=env,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=cwd,
                start_new_session=True,
            )


            async def read_stdout():
                assert proc.stdout is not None
                pending = bytearray()
                while True:
                    chunk = await proc.stdout.read(8192)
                    if not chunk:
                        break
                    stdout_chunks.append(chunk)
                    pending.extend(chunk)
                    complete_lines = []
                    while b"\n" in pending:
                        pos = pending.index(b"\n")
                        complete_lines.append(bytes(pending[:pos]))
                        del pending[:pos + 1]
                    for raw_line in complete_lines:
                        obj = _parse_json_maybe(raw_line)
                        if not obj or "_raw" in obj:
                            continue
                        if obj.get("type") == "turn.completed":
                            usage = obj.get("usage", {})
                            usage_acc["sessions_count"] += 1
                            usage_acc["total_input_tokens"] += int(usage.get("input_tokens", 0))
                            usage_acc["total_output_tokens"] += int(usage.get("output_tokens", 0))
                        msg = obj.get("msg", {})
                        if msg.get("type") == "token_count":
                            usage_acc["sessions_count"] += 1
                            usage_acc["total_input_tokens"] += int(
                                msg.get("input_tokens", 0)
                            )
                            usage_acc["total_output_tokens"] += int(
                                msg.get("output_tokens", 0)
                            )
                            usage_acc["total_reasoning_tokens"] += int(
                                msg.get("reasoning_output_tokens", 0)
                            )

            async def read_stderr():
                assert proc.stderr is not None
                while True:
                    chunk = await proc.stderr.read(8192)
                    if not chunk:
                        break
                    stderr_chunks.append(chunk)

            async def write_prompt():
                proc.stdin.write(prompt.encode("utf-8"))
                await proc.stdin.drain()
                proc.stdin.close()

            t_input = asyncio.create_task(write_prompt())
            t_out = asyncio.create_task(read_stdout())
            t_err = asyncio.create_task(read_stderr())

            try:
                await asyncio.wait_for(proc.wait(), timeout=float(os.environ.get("CODEX_PHASE_TIMEOUT", "900")))
            except asyncio.TimeoutError:
                if os.name == "nt":
                    killer = await asyncio.create_subprocess_exec(
                        "taskkill", "/PID", str(proc.pid), "/T", "/F",
                        stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
                    await killer.wait()
                else:
                    os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
                await proc.wait()
                self.logger.error("Codex phase timed out")
            await asyncio.gather(t_input, t_out, t_err)

            stdout_str = b"".join(stdout_chunks).decode("utf-8", errors="replace")
            stderr_str = b"".join(stderr_chunks).decode("utf-8", errors="replace")

            api_usage = {
                "total_cost_usd": 0.0,
                "total_input_tokens": usage_acc["total_input_tokens"],
                "total_cache_creation_tokens": 0,
                "total_cache_read_tokens": 0,
                "total_output_tokens": usage_acc["total_output_tokens"],
                "total_reasoning_tokens": usage_acc["total_reasoning_tokens"],
                "sessions_count": usage_acc["sessions_count"],
                "parsing_errors": [],
            }

            if usage_acc["sessions_count"] > 0:
                self.logger.info(
                    f"Codex usage: sessions={usage_acc['sessions_count']}, "
                    f"input={usage_acc['total_input_tokens']}, "
                    f"output={usage_acc['total_output_tokens']}, "
                    f"reasoning={usage_acc['total_reasoning_tokens']}"
                )
            else:
                self.logger.warning("No Codex token_count frames captured during execution")

            return {
                "stdout": stdout_str,
                "stderr": stderr_str,
                "returncode": proc.returncode,
                "api_usage": api_usage,
            }

        except Exception as e:
            self.logger.error(f"Codex execution failed: {e}")
            return {
                "stdout": "",
                "stderr": str(e),
                "returncode": 1,
                "api_usage": self.parse_usage(""),
            }

    # Prompt generation  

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
        return prompts.phase3_with_rag_atomic(task, **common)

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
        extra = {}
        if enable_catalog_rematch:
            extra = dict(catalog_collection=settings["catalog_collection"],
                         enable_catalog_rematch=True)
        return prompts.refinement_with_rag_atomic(
            task, previous_feedback, iteration, **common, **extra)

    # Workspace helpers

    def _configure_phase_tools(self, phase_name: str):
        if self.use_codeql_compile_mcp:
            self._write_codex_config(
                include_chroma=self.ablation_mode not in _NO_CHROMA_MODES,
                include_codeql=self.ablation_mode not in _NO_LSP_MODES,
                include_compile=phase_name.startswith("phase3_iter_"))

    def _write_codex_config(self, include_chroma: bool, include_codeql: bool, include_compile: bool = False):
        """Build per-process overrides without writing the global Codex config."""
        servers = {}
        if include_chroma:
            settings = self.knowledge_settings
            allowed_keys = [
                "guides_collection", "reference_collection", "python_stdlib_collection",
                "local_queries_collection", "qll_collection", "metaop_collection",
                "cwe_collection", "cve_collection"]
            if self._prompt_mode() == "rag_atomic":
                allowed_keys.append("catalog_collection")
            allowed = sorted({settings[k] for k in allowed_keys if settings[k]})
            servers["chroma"] = {
                "command": sys.executable,
                "args": [str(Path(__file__).resolve().parents[2] / "scripts/chroma_readonly_mcp.py"),
                         "--max-calls", "50", "--allow", *allowed,
                         *([] if self._include_ql() else ["--library-only", *sorted({settings[k] for k in ("local_queries_collection", "qll_collection") if settings[k]})])],
                "env": {"CHROMA_HOST": CHROMA_HOST or "", "CHROMA_PORT": str(CHROMA_PORT),
                        "CHROMA_AUTH_TOKEN": CHROMA_AUTH_TOKEN,
                        "CHROMA_DB_PATH": os.path.abspath(CHROMA_DB_PATH)},
                "startup_timeout_sec": 60,
                "default_tools_approval_mode": "approve",
            }
        if include_codeql:
            servers["codeql"] = {
                "command": "node",
                "args": [str(Path(CODEQL_LSP_MCP_PATH).resolve() / "dist" / "index.js")],
                "env": {"CODEQL_PATH": os.path.abspath(CODEQL_PATH),
                        "EXPERIMENT_OUTPUT_ROOT": self.experiment_output_root,
                        "EXPERIMENT_CURRENT_OUTPUT": str(Path(self.output_dir).resolve())},
                "default_tools_approval_mode": "approve",
            }
        if include_compile:
            servers["codeql_compile"] = {
                "command": sys.executable,
                "args": [str(Path(__file__).resolve().parents[2] / "scripts/codeql_compile_mcp.py"),
                         "--query-dir", str(Path(self.output_dir).resolve())],
                "env": {"CODEQL_PATH": os.path.abspath(CODEQL_PATH)},
                "tool_timeout_sec": 120,
                "default_tools_approval_mode": "approve",
            }
        runtime_path = str(Path(CODEQL_PATH).resolve().parent.parent)
        permission_profile = {
            "experiment": {
                "extends": ":workspace",
                "filesystem": {runtime_path: "deny"},
            }
        }
        root = Path(self.experiment_output_root).resolve(strict=True)
        current = Path(self.output_dir).resolve(strict=True)
        if current == root or not current.is_relative_to(root):
            raise ValueError('Current results must be inside experiment output root')
        permission_profile['experiment']['filesystem'].update({str(root): 'deny', str(current): 'write'})
        overrides = {
            "mcp_servers": servers,
            "model_reasoning_effort": self.model_reasoning_effort or "medium",
            "approval_policy": "never",
            "default_permissions": "experiment",
            "permissions": permission_profile,
        }
        # Keep provider routing, but exclude global MCP, instructions and project settings.
        config = Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex"))) / "config.toml"
        if config.is_file():
            existing = tomllib.loads(config.read_text(encoding="utf-8"))
            for key in ("model_provider", "model_providers"):
                if key in existing:
                    overrides[key] = existing[key]
        provider = os.environ.get("CODEX_MODEL_PROVIDER", "").strip()
        if provider:
            overrides["model_provider"] = provider
        self.config_args = []
        for key, value in overrides.items():
            self.config_args.extend(["-c", key + "=" + _toml_value(value)])
        self._validate_runtime_isolation(runtime_path)
        self._validate_output_isolation()
        self.logger.info(
            "Prepared invocation-local MCP configuration "
            "(chroma=%s, codeql=%s, denied_runtime=%s)",
            include_chroma, include_codeql, runtime_path,
        )

    def _validate_runtime_isolation(self, runtime_path: str):
        """Fail closed if the runtime denial is absent or ineffective."""
        rendered = " ".join(self.config_args)
        if 'default_permissions="experiment"' not in rendered:
            raise RuntimeError("Codex experiment permission profile is not selected")
        if json.dumps(runtime_path) not in rendered or '="deny"' not in rendered:
            raise RuntimeError(f"CodeQL runtime read denial is missing for {runtime_path}")

        # The Docker experiments run on Linux. Verify the effective Codex sandbox
        # without involving the model or consuming tokens. The outer Workflow has
        # already resolved CODEQL_PATH and remains able to execute it afterwards.
        if os.name != "nt":
            codeql_executable = str(Path(CODEQL_PATH).resolve())
            if not Path(codeql_executable).is_file():
                raise RuntimeError(f"CodeQL executable is missing: {codeql_executable}")
            check = subprocess.run(
                [
                    self.cli_path, "sandbox", *self.config_args,
                    "-P", "experiment",
                    "-C", str(Path(__file__).resolve().parents[2]),
                    "sh", "-c", 'test ! -r "$1"', "sh", codeql_executable,
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=30,
            )
            if check.returncode != 0:
                detail = check.stderr.strip() or check.stdout.strip()
                raise RuntimeError(
                    "Codex runtime isolation preflight failed"
                    + (f": {detail}" if detail else "")
                )


    def _validate_output_isolation(self):
        if os.name == "nt":
            raise RuntimeError("Output isolation requires Linux/Docker sandbox verification")
        with tempfile.TemporaryDirectory(dir=self.experiment_output_root) as directory:
            secret = Path(directory) / "other-example.ql"
            secret.write_text("private")
            with tempfile.TemporaryDirectory(dir=self.output_dir) as writable:
                target = Path(writable) / "probe"
                result = subprocess.run(
                    [self.cli_path, "sandbox", *self.config_args, "-P", "experiment",
                     "-C", str(Path(self.output_dir).resolve()), "sh", "-c",
                     'if cat "$1" >/dev/null 2>&1; then exit 31; fi; printf ok > "$2" && test "$(cat "$2")" = ok',
                     "sh", str(secret), str(target)], capture_output=True, text=True, timeout=30)
                if result.returncode:
                    raise RuntimeError("Output isolation verification failed: " + result.stderr)


def _toml_value(value):
    if isinstance(value, dict):
        return "{" + ", ".join(json.dumps(k) + "=" + _toml_value(v) for k, v in value.items()) + "}"
    if isinstance(value, list):
        return "[" + ", ".join(_toml_value(v) for v in value) + "]"
    return json.dumps(value, ensure_ascii=False)
