"""Linux namespace sandbox for the Pi runner and its MCP descendants.

Only runtime dependencies and one task directory exist inside the namespace.
The Python evaluator stays outside; models never receive its databases.
"""
import os
from pathlib import Path
import shutil


def sandbox_command(command, cwd, env):
    mode = env.get("PI_SANDBOX", "off")
    if mode == "off":
        return command
    if mode != "bwrap" or os.name != "posix" or not shutil.which("bwrap"):
        raise RuntimeError("PI_SANDBOX=bwrap requires Linux and bubblewrap; no unsandboxed fallback")
    workspace = Path(cwd).resolve(strict=True)
    output_root = Path(env.get("EXPERIMENT_OUTPUT_ROOT", "/app/output")).resolve()
    if workspace == output_root or output_root not in workspace.parents:
        raise ValueError("Sandbox workspace must be a strict child of EXPERIMENT_OUTPUT_ROOT")
    root = Path(__file__).resolve().parents[2]
    if root != Path("/app"):
        raise ValueError("The bwrap profile requires the /app Docker layout")
    if not env.get("CHROMA_HOST"):
        raise ValueError("The Docker sandbox requires remote Chroma (CHROMA_HOST)")
    args = ["bwrap", "--die-with-parent", "--unshare-user", "--unshare-pid",
            "--unshare-ipc", "--unshare-uts", "--new-session", "--cap-drop", "ALL"]
    # Empty root: do not bind /, /app, /home, or the experiment output root.
    for path in ("/usr", "/bin", "/sbin", "/lib", "/lib64", "/etc",
                 "/opt/venv", "/app/src", "/app/scripts",
                 "/app/tools/pi-agent", "/app/tools/codeql-lsp-mcp", "/app/codeql_runtime"):
        if Path(path).exists():
            args += ["--ro-bind", path, path]
    agent_dir = Path(env.get("PI_AGENT_DIR", "/home/appuser/.pi/agent")).resolve()
    # Only model metadata, not personal settings/skills/session/auth discovery.
    models = agent_dir / "models.json"
    if not models.is_file():
        raise FileNotFoundError(f"Missing explicit Pi model configuration: {models}")
    args += ["--dir", str(agent_dir), "--ro-bind", str(models), str(models),
             "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
             "--setenv", "HOME", "/tmp/pi-home", "--dir", "/tmp/pi-home",
             "--setenv", "TMPDIR", "/tmp", "--setenv", "PYTHONDONTWRITEBYTECODE", "1",
             "--setenv", "PI_SANDBOX_ACTIVE", "1",
             "--bind", str(workspace), str(workspace), "--chdir", str(workspace), "--"]
    return args + command
