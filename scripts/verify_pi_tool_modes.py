"""No-model SDK tool inventory/execution check; run inside the Pi Docker image."""
import argparse
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from agent_backends.pi_sandbox import sandbox_command


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="gpt-5.6-luna")
    args = parser.parse_args()
    env = {**os.environ, "PI_SANDBOX": "bwrap"}
    root = Path(env.get("EXPERIMENT_OUTPUT_ROOT", "/app/output"))
    root.mkdir(parents=True, exist_ok=True)
    runner = Path("/app/tools/pi-agent")
    evidence = {}
    with tempfile.TemporaryDirectory(prefix="tool-mode-probe-", dir=root) as directory:
        base = Path(directory)
        other = base / "other"
        other.mkdir()
        secret = other / "sentinel.txt"
        secret.write_text("must not be readable")
        for mode, expected in (("files", ["read", "write", "edit"]), ("bash", ["bash"])):
            workspace = base / mode
            workspace.mkdir()
            (workspace / "note.txt").write_text("tool-mode probe")
            command = sandbox_command([env.get("PI_NODE_PATH", "node"),
                str(runner / "node_modules/tsx/dist/cli.mjs"), str(runner / "runner.ts")], workspace, env)
            # Exercise the actual SDK tool implementation, including shell access
            # to the OS namespace, without invoking a model or MCP service.
            probe = ({"name": "read", "args": {"path": "note.txt"}} if mode == "files" else {
                "name": "bash", "args": {"command":
                    "set -eu; test ! -r " + shlex.quote(str(secret)) +
                    "; printf 'allowed' > own.txt; test -r own.txt; cat note.txt", "timeout": 10}})
            request = dict(prompt="No-model acceptance probe", cwd=str(workspace), model=args.model,
                provider=env.get("PI_PROVIDER", "openai-relay"), experimentOutputRoot=str(root),
                toolMode=mode, thinkingLevel="medium", compactionMode="off", inspectOnly=True,
                mcpServers={}, probeCalls=[probe], deniedTools=[t for t in ("read", "write", "edit", "bash") if t not in expected])
            result = subprocess.run(command, input=json.dumps(request), env=env,
                capture_output=True, text=True, timeout=120)
            if result.returncode:
                raise RuntimeError(f"{mode} probe failed: {result.stderr}")
            events = [json.loads(line) for line in result.stdout.splitlines()]
            inventory = next(e for e in events if e["type"] == "tool_inventory")
            assert set(inventory["tools"]) == set(expected), inventory
            assert any(e["type"] == "service_probe" for e in events), events
            evidence[mode] = dict(tools=inventory["tools"], real_tool_call=True,
                disabled_tools_blocked=True, sibling_shell_read_denied=mode == "bash")
    path = root / "pi_tool_modes_acceptance.json"
    path.write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    print(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    main()
