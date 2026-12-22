"""Pi transport with phase-scoped MCP services and fresh sessions."""
import asyncio
import json
import os
from pathlib import Path
import re
import sys
import uuid
import math
from .pi_sandbox import sandbox_command
from .pi_compaction import compaction_mode, feedback_outcome
try:
    from ..process_lifecycle import stop_process_tree
except ImportError:
    from process_lifecycle import stop_process_tree

from . import AgentBackend
from .query_prompts import QueryPromptMixin


class PiBackend(QueryPromptMixin, AgentBackend):
    def __init__(self, model, logger, ablation_mode="no_rag", use_codeql_compile_mcp=False):
        super().__init__(model, logger, ablation_mode)
        self.use_codeql_compile_mcp = use_codeql_compile_mcp and ablation_mode != "no_tools"
        self._processes = set()
        self._feedback_blocks = []
        self.catalog_mode = "compact"

    def register_feedback(self, feedback):
        self._feedback_blocks.append({"text": feedback, "outcome": feedback_outcome(feedback)})

    def _use_codeql_mcp(self):
        return self.ablation_mode in ("full", "no_ast", "no_docs") or self.ablation_mode.endswith("_mcp")

    def _mcp_servers(self, phase_name, env):
        """Only configured services exist in the child; no ambient MCP discovery."""
        try:
            from ..config import (CHROMA_HOST, CHROMA_PORT, CHROMA_AUTH_TOKEN,
                                  CHROMA_DB_PATH, CODEQL_PATH, CODEQL_LSP_MCP_PATH)
        except ImportError:  # Direct ``python src/ql_agent.py`` compatibility.
            from config import (CHROMA_HOST, CHROMA_PORT, CHROMA_AUTH_TOKEN,
                                CHROMA_DB_PATH, CODEQL_PATH, CODEQL_LSP_MCP_PATH)
        root = Path(__file__).resolve().parents[2]
        servers = {}
        if self.ablation_mode not in ("no_tools", "no_rag", "no_rag_no_feedback", "no_docs"):
            settings = self.knowledge_settings
            keys = ["guides_collection", "reference_collection", "python_stdlib_collection",
                    "local_queries_collection", "qll_collection", "metaop_collection", "cwe_collection", "cve_collection"]
            if self._prompt_mode() == "rag_atomic":
                keys.append("catalog_collection")
            allowed = sorted({settings[k] for k in keys if settings[k]})
            library_only = sorted({settings[k] for k in ("local_queries_collection", "qll_collection") if settings[k]})
            servers["chroma"] = dict(command=sys.executable,
                args=[str(root / "scripts/chroma_readonly_mcp.py"),
                      "--max-calls", "120", "--catalog-mode", self.catalog_mode,
                      *(["--catalog-collection", settings["catalog_collection"]]
                        if self._prompt_mode() == "rag_atomic" and settings['catalog_collection'] else []),
                      "--allow", *allowed,
                      *([] if self._include_ql() else ["--library-only", *library_only])],
                env={"CHROMA_HOST": env.get("CHROMA_HOST", CHROMA_HOST or ""),
                     "CHROMA_PORT": env.get("CHROMA_PORT", str(CHROMA_PORT)),
                     "CHROMA_AUTH_TOKEN": env.get("CHROMA_AUTH_TOKEN", CHROMA_AUTH_TOKEN),
                     "CHROMA_DB_PATH": str(Path(env.get("CHROMA_DB_PATH", CHROMA_DB_PATH)).resolve())})
        if self._use_codeql_mcp():
            servers["codeql"] = dict(command=env.get("PI_NODE_PATH", "node"),
                args=[str(Path(env.get("CODEQL_LSP_MCP_PATH", CODEQL_LSP_MCP_PATH)).resolve() / "dist/index.js")],
                env={"CODEQL_PATH": str(Path(env.get("CODEQL_PATH", CODEQL_PATH)).resolve()),
                     "EXPERIMENT_OUTPUT_ROOT": self.experiment_output_root,
                     "EXPERIMENT_CURRENT_OUTPUT": self.output_dir})
        if self.use_codeql_compile_mcp and phase_name.startswith("phase3_iter_"):
            servers["codeql_compile"] = dict(command=sys.executable,
                args=[str(root / "scripts/codeql_compile_mcp.py"), "--query-dir", self.output_dir],
                env={"CODEQL_PATH": str(Path(env.get("CODEQL_PATH", CODEQL_PATH)).resolve())})
        for server in servers.values():
            server.update(exposure="direct", timeout=120, cwd=self.output_dir)
        return servers

    @staticmethod
    def _tool_names(prompt):
        # Longest exact tokens first, avoiding changes to collection and file names.
        names = {name: "chroma" for name in (
            "chroma_query_documents", "chroma_get_documents",
            "chroma_get_catalog_page", "chroma_get_catalog_page_full",
            "chroma_resolve_catalog_entries")}
        names.update({"codeql_" + n: "codeql" for n in
                      ("complete", "hover", "definition", "diagnostics", "format", "references", "open_file", "update_file", "set_workspace")})
        names["codeql_compile"] = "codeql_compile"
        return re.sub(r"(?<![\w])(" + "|".join(names) + r")(?![\w])",
                      lambda m: "mcp__" + names[m[0]] + "__" + m[0], prompt)

    def create_phase2_prompt(self, *args, **kwargs):
        return self._tool_names(super().create_phase2_prompt(*args, **kwargs))

    def create_phase3_initial_prompt(self, *args, **kwargs):
        return self._tool_names(super().create_phase3_initial_prompt(*args, **kwargs))

    def create_refinement_prompt(self, *args, **kwargs):
        return self._tool_names(super().create_refinement_prompt(*args, **kwargs))

    def setup_workspace(self, output_dir, task):
        self._feedback_blocks = []
        self.catalog_mode = os.environ.get("PI_CATALOG_MODE", "compact").strip().lower()
        if self.catalog_mode not in ("full", "compact", "two-stage"):
            raise ValueError("Invalid PI_CATALOG_MODE")
        self.output_dir = str(Path(output_dir).resolve())
        self.knowledge_settings = self._prompt_settings(task)
        self.experiment_output_root = str(Path(os.environ.get("EXPERIMENT_OUTPUT_ROOT", str(Path(output_dir).parent))).resolve())
        self.logger.info("Pi file tools restricted to task output; use Docker for host isolation")
        self.logger.info("Pi catalog mode: %s", self.catalog_mode)
        return None

    def get_tool_prefix(self):
        return ""

    @staticmethod
    def extract_text_output(stdout):
        # Workflow consumes plain final text; raw Pi events live in a sidecar.
        return stdout

    @staticmethod
    def parse_usage(stdout):
        usage = dict(total_cost_usd=0.0, total_input_tokens=0,
                     total_output_tokens=0, total_cache_read_tokens=0,
                     total_cache_creation_tokens=0, total_reasoning_tokens=0,
                     sessions_count=0, parsing_errors=[])
        for line in stdout.splitlines():
            try:
                event = json.loads(line)
                if event.get("type") not in ("message_end", "compaction_usage"):
                    continue
                message = event.get("message", {}) if event.get("type") == "message_end" else {
                    "role": "assistant", "usage": event.get("usage") or {}}
                if message.get("role") != "assistant":
                    continue
                value = message.get("usage", {})
                for target, source in (("total_input_tokens", "input"),
                                       ("total_output_tokens", "output"),
                                       ("total_cache_read_tokens", "cacheRead"),
                                       ("total_cache_creation_tokens", "cacheWrite")):
                    usage[target] += value.get(source, 0)
                usage["total_cost_usd"] += value.get("cost", {}).get("total", 0)
            except (ValueError, TypeError, AttributeError) as exc:
                usage["parsing_errors"].append(str(exc))
        return usage

    async def execute_prompt(self, prompt, env, cwd, phase_name):
        runner = Path(__file__).resolve().parents[2] / "tools" / "pi-agent"
        # Invoke the tsx CLI through Node instead of using ``node --import``.
        # On Windows, --import treats a drive-letter path as a package specifier
        # and rejects it with ERR_INVALID_MODULE_SPECIFIER.
        command = [env.get("PI_NODE_PATH", "node"),
                   str(runner / "node_modules" / "tsx" / "dist" / "cli.mjs"),
                   str(runner / "runner.ts")]
        request = dict(prompt=prompt, cwd=str(Path(cwd).resolve()), model=self.model,
                       toolMode=env.get("PI_TOOL_MODE", "files"),
                       compactionMode=('native' if phase_name == 'phase2_native' or (phase_name == 'phase2' and env.get('PI_PHASE2_STRATEGY') == 'native')
                                       else compaction_mode(env)),
                       feedbackBlocks=[b for b in self._feedback_blocks[:-3] if b["text"] and b["text"] in prompt
                                       and all(b["text"] not in recent["text"] for recent in self._feedback_blocks[-3:])],
                       sessionId=uuid.uuid4().hex, phase=phase_name,
                       maxTurns=int(env.get("PI_MAX_TURNS", "50")),
                       provider=env.get("PI_PROVIDER", ""),
                       thinkingLevel=env.get("PI_THINKING_LEVEL", "medium"),
                       catalogMode=self.catalog_mode,
                       experimentOutputRoot=getattr(
                           self, "experiment_output_root", str(Path(cwd).resolve().parent)),
                       mcpServers=self._mcp_servers(phase_name, env) if hasattr(self, "output_dir") else {})
        if phase_name == 'phase2_merge':
            request['mcpServers'] = {}
        timeout = float(env.get("PI_TIMEOUT_SECONDS", "900"))
        if not math.isfinite(timeout) or timeout <= 0 or request["maxTurns"] <= 0:
            raise ValueError("PI_TIMEOUT_SECONDS and PI_MAX_TURNS must be positive")
        request["timeoutSeconds"] = timeout
        if request["toolMode"] not in ("files", "bash"):
            raise ValueError("PI_TOOL_MODE must be files or bash")
        if request["toolMode"] == "bash" and env.get("PI_SANDBOX") != "bwrap":
            raise ValueError("PI_TOOL_MODE=bash requires Docker/bwrap")
        command = sandbox_command(command, cwd, env)
        for suffix in ("pi_events.jsonl", "pi_stderr.log"):
            previous = Path(cwd, f"{phase_name}_{suffix}")
            if previous.exists():
                archive = Path(cwd, ".interrupted", request["sessionId"])
                archive.mkdir(parents=True, exist_ok=True)
                previous.replace(archive / previous.name)
        try:
            proc = await asyncio.create_subprocess_exec(
                *command, cwd=cwd, env=env, stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
                start_new_session=os.name != "nt")
        except OSError as exc:
            return dict(stdout="", stderr=f"Cannot start Pi runner: {exc}. Install tools/pi-agent dependencies and set PI_NODE_PATH.", returncode=1, api_usage=self.parse_usage(""))
        self._processes.add(proc)
        event_path = Path(cwd, f"{phase_name}_pi_events.jsonl")
        stderr_path = Path(cwd, f"{phase_name}_pi_stderr.log")

        async def drain(reader, path):
            chunks = []
            with path.open("wb") as stream:
                while chunk := await reader.read(65536):
                    chunks.append(chunk)
                    stream.write(chunk)
                    stream.flush()
            return b"".join(chunks)

        async def communicate():
            stdout_task = asyncio.create_task(drain(proc.stdout, event_path))
            stderr_task = asyncio.create_task(drain(proc.stderr, stderr_path))
            try:
                proc.stdin.write(json.dumps(request).encode())
                await proc.stdin.drain()
            except (BrokenPipeError, ConnectionResetError):
                pass
            finally:
                proc.stdin.close()
            out, err = await asyncio.gather(stdout_task, stderr_task)
            await proc.wait()
            return out, err

        task = asyncio.create_task(communicate())
        timed_out = False
        try:
            # Runner has its own deadline; allow bounded abort/MCP shutdown time.
            out, err = await asyncio.wait_for(asyncio.shield(task), timeout + 10)
        except (asyncio.TimeoutError, asyncio.CancelledError) as exc:
            await stop_process_tree(proc)
            out, err = await asyncio.wait_for(task, 10)
            if isinstance(exc, asyncio.CancelledError):
                raise
            timed_out = True
        finally:
            await stop_process_tree(proc)
            self._processes.discard(proc)
        raw = out.decode("utf-8", errors="replace")
        stderr = err.decode("utf-8", errors="replace")
        usage = self.parse_usage(raw)
        usage["sessions_count"] = 1
        result = None
        protocol_error = False
        for line in raw.splitlines():
            try:
                event = json.loads(line)
                if event.get("type") == "result":
                    result = event
            except (ValueError, AttributeError):
                protocol_error = True
        code = proc.returncode
        if timed_out:
            code, stderr = 124, stderr + "\nPi runner timed out"
        elif (protocol_error or result is None or result.get("success") is not True
              or not isinstance(result.get("text"), str) or not result["text"].strip()):
            code = code or 1
            stderr += "\nPi runner failed or did not emit a valid final result"
        reason = "timeout" if timed_out else (result or {}).get("stopReason")
        if reason == "timeout":
            code = 124
        return dict(stdout=result.get("text", "") if result and isinstance(result.get("text"), str) else "", stderr=stderr,
                    returncode=code, api_usage=usage, stop_reason=reason,
                    session_id=request["sessionId"])

    async def cleanup(self):
        for process in list(self._processes):
            await stop_process_tree(process)
            self._processes.discard(process)
