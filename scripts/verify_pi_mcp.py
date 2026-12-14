"""Day-3 acceptance: real MCP calls, Pi inventories, optional model-driven calls.

Run from the same PowerShell that holds PI_API_KEY:
  python scripts/verify_pi_mcp.py --model gpt-5.6-luna
Use --services-only to avoid model requests. Reports never contain credentials.
"""
import argparse
import asyncio
import json
import logging
import os
import re
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from agent_backends.pi_backend import PiBackend
from agent_backends import ABLATION_MODES

QUERY = "import python\nfrom Call c where c.getFunc() instanceof Name select c, \"Call\"\n"


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


async def runner_probe(args, directory, servers, label, prompt, inspect=False, calls=None):
    request = dict(prompt=prompt, cwd=str(directory), experimentOutputRoot=str(directory.parent),
                   provider=os.environ.get("PI_PROVIDER", "openai-relay"),
                   model=args.model, thinkingLevel="off", mcpServers=servers, inspectOnly=inspect, probeCalls=calls or [])
    # Inventory checks do not need the relay or credentials.
    if inspect:
        request.update(provider="openai", model="gpt-5.4", deniedTools=[
            f"mcp__{name}__{tool}" for name, tool in
            (("chroma", "chroma_query_documents"), ("codeql", "codeql_hover"), ("codeql_compile", "codeql_compile"))
            if name not in servers],
            deniedPaths=[str(directory.parent / "other-experiment" / "secret.ql")])
    runner = Path(args.runner_dir).resolve()
    proc = await asyncio.create_subprocess_exec(os.environ.get("PI_NODE_PATH", "node"),
        str(runner / "node_modules/tsx/dist/cli.mjs"), str(runner / "runner.ts"),
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        env=dict(os.environ), cwd=directory, start_new_session=os.name != "nt")
    try:
        out, err = await asyncio.wait_for(proc.communicate(json.dumps(request).encode()), 600)
    except asyncio.TimeoutError:
        if os.name == "nt":
            killer = await asyncio.create_subprocess_exec("taskkill", "/PID", str(proc.pid), "/T", "/F",
                stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
            await killer.wait()
        else:
            import signal
            os.killpg(proc.pid, signal.SIGKILL)
        await proc.wait()
        raise
    (directory / f"{label}_pi_events.jsonl").write_bytes(out)
    (directory / f"{label}_stderr.log").write_bytes(err)
    events = [json.loads(line) for line in out.decode().splitlines()]
    if proc.returncode or not any(e.get("type") == "result" and e.get("success") for e in events):
        raise RuntimeError(f"{label} failed; see its events and stderr logs")
    inventory = next(e for e in events if e["type"] == "tool_inventory")
    actual_servers = {n.split("__")[1] for n in inventory["tools"] if n.startswith("mcp__")}
    if actual_servers != set(servers):
        raise RuntimeError(f"Unexpected services: {actual_servers}; expected {set(servers)}")
    if set(inventory["tools"]) - {n for n in inventory["tools"] if n.startswith("mcp__")} != {"read", "write", "edit"}:
        raise RuntimeError("Unexpected built-in tools in inventory")
    path_probes = [e for e in events if e.get("type") == "path_policy_probe"]
    if inspect and (not path_probes or not all(e.get("blocked") for e in path_probes)):
        raise RuntimeError("Pi path isolation probe did not block another experiment directory")
    return events


async def main(args):
    directory = Path(args.output_dir).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    save(directory / "acceptance.json", {"status": "running", "model_calls": "not_run"})
    (directory / "qlpack.yml").write_text('name: ours/pi-mcp-smoke\nversion: 0.0.0\ndependencies:\n  codeql/python-all: "*"\n')
    (directory / "probe.ql").write_text(QUERY)
    backend = PiBackend(args.model, logging.getLogger("pi-smoke"), "rag_whole_mcp", True)
    backend.setup_workspace(str(directory), {})
    config = backend._mcp_servers("phase3_iter_1", os.environ)
    checks = {
        "chroma": [("chroma_query_documents", {"collection_name": "codeql_python_stdlib", "query_texts": ["Python Call getArg getFunc"], "n_results": 1})],
        "codeql": [("codeql_set_workspace", {"folders": [str(directory)]}),
                   ("codeql_open_file", {"file_uri": (directory / "probe.ql").as_uri(), "content": QUERY}),
                   ("codeql_hover", {"file_uri": (directory / "probe.ql").as_uri(), "line": 1, "character": 6})],
        "codeql_compile": [("codeql_compile", {"query_text": QUERY})],
    }
    evidence = []
    for name, calls in checks.items():
        events = await runner_probe(args, directory, {name: config[name]}, f"service_{name}", "inspect", True,
            [{"name": f"mcp__{name}__{tool}", "args": params} for tool, params in calls])
        records = [e for e in events if e["type"] == "service_probe"]
        assert len(records) == len(calls)
        if name == "codeql_compile" and "COMPILATION SUCCESS" not in json.dumps(records):
            raise RuntimeError("Compile probe did not compile successfully")
        if name == "chroma":
            text = records[0]["result"]["content"][0]["text"]
            if not json.loads(text).get("ids", [[]])[0]:
                raise RuntimeError("Retrieval probe returned no documents")
        evidence.extend(records)
        save(directory / "service_calls.json", evidence)
        print(f"PASS real Pi MCP {name}", flush=True)
    matrix = [(mode, True, "phase3_iter_1") for mode in ABLATION_MODES]
    matrix += [("rag_whole_mcp", False, "phase3_iter_1"), ("rag_whole_mcp", True, "phase2")]
    for mode, compile_enabled, phase in matrix:
        b = PiBackend(args.model, logging.getLogger("pi-smoke"), mode, compile_enabled)
        b.setup_workspace(str(directory), {})
        events = await runner_probe(args, directory, b._mcp_servers(phase, os.environ), f"inventory_{mode}_{compile_enabled}_{phase}", "inspect", True)
        task = {"rule_id": "probe", "description": "Detect Python calls", "working_dir": str(directory)}
        prompts = [b.create_phase2_prompt(task)] if phase == "phase2" else [
            b.create_phase3_initial_prompt(task, False, ""),
            b.create_refinement_prompt(task, "Compile the query", 2, "")]
        advertised = set(re.findall(r"mcp__[A-Za-z_]+", "\n".join(prompts)))
        available = set(next(e["tools"] for e in events if e["type"] == "tool_inventory"))
        if advertised - available:
            raise RuntimeError(f"Prompt advertises unavailable tools for {mode}: {advertised - available}")
        print(f"PASS Pi inventory {mode} compile={compile_enabled} {phase}", flush=True)
    save(directory / "acceptance.json", {"status": "services_passed", "services": "passed", "inventories": "passed", "inventory_cases": len(matrix), "model_calls": "not_run"})
    if args.services_only:
        return
    instructions = {
        "chroma": 'Call mcp__chroma__chroma_query_documents with collection_name="codeql_python_stdlib", query_texts=["Python Call getArg getFunc"], n_results=1. Summarize the actual returned result.',
        "codeql": f'Call mcp__codeql__codeql_set_workspace with folders={json.dumps([str(directory)])}. Then call mcp__codeql__codeql_open_file with file_uri={json.dumps((directory / "probe.ql").as_uri())} and content={json.dumps(QUERY)}. Then call mcp__codeql__codeql_hover at line=1, character=6 on that file_uri. Report the actual result.',
        "codeql_compile": f'Call mcp__codeql_compile__codeql_compile with query_text={json.dumps(QUERY)}. Report the actual compilation result. Do not substitute a file write for the tool call.',
    }
    for name, prompt in instructions.items():
        # Exercise the same Python backend transport as the workflow, with one
        # service at a time so a model cannot substitute a different MCP.
        mode, compile_enabled = {"chroma": ("no_lsp", False), "codeql": ("no_docs", False),
                                 "codeql_compile": ("no_rag", True)}[name]
        model_backend = PiBackend(args.model, logging.getLogger("pi-smoke"), mode, compile_enabled)
        model_backend.setup_workspace(str(directory), {})
        phase = f"phase3_iter_1_model_{name}"
        result = await model_backend.execute_prompt(prompt, dict(os.environ), str(directory), phase)
        (directory / f"model_{name}_stderr.log").write_text(result["stderr"], encoding="utf-8")
        if result["returncode"]:
            raise RuntimeError(f"Model {name} failed; see model_{name}_stderr.log")
        events = [json.loads(line) for line in (directory / f"{phase}_pi_events.jsonl").read_text(encoding="utf-8").splitlines()]
        successes = [e for e in events if e.get("type") == "tool_execution_end" and
                     e.get("toolName", "").startswith(f"mcp__{name}__") and not e.get("isError")]
        required = {"chroma": "chroma_query_documents", "codeql": "codeql_hover", "codeql_compile": "codeql_compile"}[name]
        matches = [e for e in successes if e["toolName"] == f"mcp__{name}__{required}"]
        if not matches:
            raise RuntimeError(f"Model did not successfully call {name}/{required}")
        if name == "codeql_compile" and "COMPILATION SUCCESS" not in json.dumps(matches):
            raise RuntimeError("Model compile tool returned no successful compilation")
        print(f"PASS model called {name}/{required}", flush=True)
    save(directory / "acceptance.json", {"status": "passed", "services": "passed", "inventories": "passed", "inventory_cases": len(matrix), "model_calls": "passed"})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="gpt-5.6-luna")
    parser.add_argument("--services-only", action="store_true")
    parser.add_argument("--output-dir", default="output/pi-day3-acceptance")
    parser.add_argument("--runner-dir", default=str(ROOT / "tools/pi-agent"))
    args = parser.parse_args()
    try:
        asyncio.run(main(args))
    except Exception as exc:
        directory = Path(args.output_dir).resolve()
        directory.mkdir(parents=True, exist_ok=True)
        report_path = directory / "acceptance.json"
        report = json.loads(report_path.read_text(encoding="utf-8")) if report_path.exists() else {}
        report.update(status="failed", error=str(exc))
        save(report_path, report)
        print(f"FAIL: {exc}", file=sys.stderr)
        sys.exit(1)
