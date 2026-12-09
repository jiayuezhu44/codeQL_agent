"""Keep the existing Codex/RAG backend and enable the QLCoder AST cache."""
import tomllib

from .codex_backend import CodexBackend, _toml_value
from ..adapter_QLCoder import AST_COLLECTION


class CodexBackendQLCoder(CodexBackend):
    def create_phase2_prompt(self, task, *args, **kwargs):
        """Build the normal Phase 2 prompt, then add the QLCoder data contract."""
        from src.agent_backends import codex_prompt_QLCoder as qlcoder_prompts

        return qlcoder_prompts.augment_phase2_prompt(
            super().create_phase2_prompt(task, *args, **kwargs), task
        )

    def create_phase3_initial_prompt(self, task, *args, **kwargs):
        """Build the normal Phase 3 prompt with paired-database semantics."""
        from src.agent_backends import codex_prompt_QLCoder as qlcoder_prompts

        return qlcoder_prompts.augment_phase3_prompt(
            super().create_phase3_initial_prompt(task, *args, **kwargs), task
        )

    def create_refinement_prompt(self, task, *args, **kwargs):
        """Build the normal retry prompt and add QLCoder feedback semantics."""
        from src.agent_backends import codex_prompt_QLCoder as qlcoder_prompts

        return qlcoder_prompts.augment_refinement_prompt(
            super().create_refinement_prompt(task, *args, **kwargs), task
        )

    def setup_workspace(self, output_dir, task):
        """Remember the dataset root so Codex receives diff/AST rather than labels."""
        self.qlcoder_root = task.qlcoder_root
        return super().setup_workspace(output_dir, task)

    def _write_codex_config(self, include_chroma, include_codeql, include_compile=False):
        """Extend the existing Chroma read allowlist with the AST collection."""
        super()._write_codex_config(include_chroma, include_codeql, include_compile)
        for index in range(1, len(self.config_args), 2):
            argument = self.config_args[index]
            if argument.startswith("mcp_servers="):
                servers = tomllib.loads(argument)["mcp_servers"]
                if "chroma" in servers:
                    args = servers["chroma"]["args"]
                    position = args.index("--library-only") if "--library-only" in args else len(args)
                    args.insert(position, AST_COLLECTION)
                self.config_args[index] = "mcp_servers=" + _toml_value(servers)
            elif argument.startswith("permissions="):
                permissions = tomllib.loads(argument)["permissions"]
                permissions["experiment"]["filesystem"][self.qlcoder_root] = "deny"
                self.config_args[index] = "permissions=" + _toml_value(permissions)
