"""Run the selected CSV example once in each of ten modes (sequentially)."""

import argparse
import csv
import json
import os
from pathlib import Path
import subprocess
import sys
from datetime import datetime

ROOT = Path(__file__).resolve().parents[1]
MODES = ("no_rag", "no_rag_no_feedback", "rag_atomic", "rag_whole",
         "rag_atomic_no_metaop", "rag_whole_no_metaop",
         "rag_atomic_mcp", "rag_whole_mcp",
         "rag_atomic_no_metaop_mcp", "rag_whole_no_metaop_mcp")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, default=ROOT / "datasets/ha_pilot_5.csv")
    parser.add_argument("--prepared-dir", type=Path, default=ROOT / "datasets/ha_pilot_5/prepared")
    parser.add_argument("--model", default="gpt-6-luna",
                        help="Model ID supported by the configured provider")
    parser.add_argument("--max-iteration", type=int, default=5)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--row", type=int, help="One-based CSV example index (default: first)")
    selection.add_argument("--rows", type=int, nargs="+", help="One-based CSV example indices")
    selection.add_argument("--all", action="store_true", help="Run all CSV examples")
    parser.add_argument("--modes", nargs="+", choices=MODES, default=list(MODES))
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--use-codeql-compile-mcp", action="store_true")
    args = parser.parse_args()
    if args.max_iteration < 1:
        parser.error("--max-iteration must be positive")
    with args.csv.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    indices = list(range(1, len(rows) + 1)) if args.all else (args.rows if args.rows is not None else [args.row if args.row is not None else 1])
    if not indices or len(indices) != len(set(indices)) or any(not 1 <= i <= len(rows) for i in indices):
        parser.error("Select unique row indices within the CSV data rows")
    selected = []
    for index in indices:
        row = rows[index - 1]
        rule_id = row.get("rule_id", "")
        if not rule_id or rule_id in (".", "..") or "/" in rule_id or "\\" in rule_id:
            parser.error(f"Invalid rule_id in row {index}")
        task = (args.prepared_dir / rule_id / "task.json").resolve()
        if not task.is_relative_to(args.prepared_dir.resolve()) or not task.is_file():
            parser.error(f"Missing or invalid task: {task}")
        if any(previous[1] == rule_id for previous in selected):
            parser.error(f"Duplicate selected rule_id: {rule_id}")
        selected.append((index, rule_id, task))
    output = (args.output_dir or ROOT / "output" / ("pilot_first_" + datetime.now().strftime("%Y%m%d_%H%M%S"))).resolve()
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    env.setdefault("CODEQL_METAOP_COLLECTION", "codeql_python_metaops")
    summaries = []
    for index, rule_id, task in selected:
        run_output = output if len(selected) == 1 else output / rule_id
        summaries.extend(run_example(args, index, rule_id, task, run_output, env))
        if not args.dry_run:
            (output / "summary.json").write_text(json.dumps(summaries, ensure_ascii=False, indent=2), encoding="utf-8")
    return int(any(r["exit_code"] != 0 or not r["status"].get("success") for r in summaries))


def run_example(args, index, rule_id, task, output, env):
    print(f"Example {index}: {rule_id}; modes={len(args.modes)}; iterations<={args.max_iteration}", flush=True)
    summaries = []
    for mode in args.modes:
        command = [sys.executable, str(ROOT / "src/ql_agent.py"), "--task", str(task),
                   "--agent", "codex", "--model", args.model, "--ablation-mode", mode,
                   "--max-iteration", str(args.max_iteration), "--no-cache-phase-output",
                   "--output-dir", str(output / mode)]
        if args.use_codeql_compile_mcp:
            command.append("--use-codeql-compile-mcp")
        if args.dry_run:
            print(subprocess.list2cmdline(command))
            continue
        output.mkdir(parents=True, exist_ok=True)
        print(f"Running {mode}...", flush=True)
        with (output / f"{mode}.log").open("w", encoding="utf-8") as log:
            result = subprocess.run(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
        statuses = sorted((output / mode).glob("*/run_status.json"), key=lambda p: p.stat().st_mtime)
        status = json.loads(statuses[-1].read_text(encoding="utf-8")) if statuses else {}
        summaries.append({"mode": mode, "rule_id": rule_id, "exit_code": result.returncode,
                          "status": status, "log": str(output / f"{mode}.log")})
        (output / "summary.json").write_text(json.dumps(summaries, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Finished {mode}: exit={result.returncode}; summary={output / 'summary.json'}", flush=True)
    return summaries


if __name__ == "__main__":
    raise SystemExit(main())
