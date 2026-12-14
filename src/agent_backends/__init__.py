"""Agent backend abstraction for multi-CLI support.

Each backend encapsulates:
- CLI invocation (how to run the agent)
- Workspace setup (MCP config, settings files)
- Output parsing (token usage, cost)
- Tool name prefixes (for prompt generation)
"""

from abc import ABC, abstractmethod
from typing import Dict, Optional
import logging


ABLATION_MODES = (
    "rag_whole_no_metaop_noql_mcp",
    "rag_whole_noql_mcp",
    "full", "no_tools", "no_lsp", "no_docs", "no_ast",
    "no_rag", "no_rag_no_feedback", "rag_atomic", "rag_whole",
    "rag_atomic_no_metaop", "rag_whole_no_metaop",
    "rag_atomic_mcp", "rag_whole_mcp",
    "rag_atomic_no_metaop_mcp", "rag_whole_no_metaop_mcp",
)


class AgentBackend(ABC):
    """Abstract base for agent CLI backends."""

    def __init__(self, model: str, logger: logging.Logger, ablation_mode: str = "full"):
        self.model = model
        self.logger = logger
        if ablation_mode not in ABLATION_MODES:
            raise ValueError(f"Unknown ablation_mode {ablation_mode!r}. Choose from {ABLATION_MODES}")
        self.ablation_mode = ablation_mode

    @abstractmethod
    async def execute_prompt(
        self,
        prompt: str,
        env: dict,
        cwd: str,
        phase_name: str,
    ) -> Dict:
        """Run a single prompt through the agent CLI.

        Returns dict with keys: stdout, stderr, returncode, api_usage
        """

    @abstractmethod
    def setup_workspace(self, output_dir: str, task) -> Optional[str]:
        """Prepare the workspace for this backend.

        MCP server config, config file generation,
        and any CLI-specific directory setup.

        Returns an optional config_path (e.g. for CLAUDE_DESKTOP_CONFIG).
        """

    @abstractmethod
    def get_tool_prefix(self) -> str:
        """Return the MCP tool name prefix used in prompts.

        Claude uses 'mcp__chroma__' and 'mcp__codeql__'.
        Gemini/Codex use '' 
        """

    @abstractmethod
    def parse_usage(self, stdout: str) -> Dict:
        """Parse token/cost metrics from CLI output."""

    @abstractmethod
    def create_refinement_prompt(self, task, previous_feedback: str,
                                 iteration: int, collection_name: str) -> str:
        """Create the prompt for query refinement (iteration 2+).

        Each backend may reference tools with different prefixes and use
        different prompt structures.
        """

    def get_phase3_prompts(self, task, config_path, output_dir, use_cache,
                           collection_name, iteration: int,
                           previous_feedback: Optional[str] = None) -> list:
        """Return a list of (prompt, phase_name) tuples for a phase 3 iteration.

        Most backends return a single prompt. Gemini returns two (step2 + step3)
        for iteration 1. Default implementation defers to shared prompts.
        """
        raise NotImplementedError("Subclass should override or use default flow")

    async def cleanup(self):
        """Best-effort cleanup of MCP server processes."""
        import asyncio

        for pattern in [
            "pkill -f 'chroma-mcp'",
            "pkill -f 'codeql-mcp/dist/index.js'",
            "pkill -f 'codeql.*language-server'",
        ]:
            try:
                p = await asyncio.create_subprocess_shell(
                    pattern,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                await p.communicate()
            except Exception:
                pass

        self.logger.info("MCP servers cleanup completed")


def create_backend(agent_type: str, model: str, logger: logging.Logger,
                   ablation_mode: str = "full", use_codeql_compile_mcp: bool = True) -> AgentBackend:
    """Factory function to create the appropriate backend."""
    if agent_type == "pi":
        from .pi_backend import PiBackend
        return PiBackend(model, logger, ablation_mode, use_codeql_compile_mcp)
    if use_codeql_compile_mcp and agent_type != "codex":
        raise ValueError("Compile MCP is currently supported only by the Codex backend")
    if agent_type == "claude":
        from .claude_backend import ClaudeBackend
        return ClaudeBackend(model, logger, ablation_mode=ablation_mode)
    elif agent_type == "gemini":
        from .gemini_backend import GeminiBackend
        return GeminiBackend(model, logger, ablation_mode=ablation_mode)
    elif agent_type == "codex":
        from .codex_backend import CodexBackend
        return CodexBackend(model, logger, ablation_mode=ablation_mode,
                            use_codeql_compile_mcp=use_codeql_compile_mcp)
    else:
        raise ValueError(
            f"Unknown agent type: {agent_type!r}. Available: claude, gemini, codex, pi"
        )
