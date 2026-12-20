"""Run the selected CSV example once in each of ten modes (sequentially)."""

from concurrent.futures import ThreadPoolExecutor, as_completed
import argparse
import csv
import json
import os
from pathlib import Path
import subprocess
import sys
from datetime import datetime

ROOT = Path(__file__).resolve().parents[1]
NOQL_MODE = "rag_whole_no_metaop_noql_mcp"
MODES = ("no_rag", "no_rag_no_feedback", "rag_atomic", "rag_whole",
         "rag_atomic_no_metaop", "rag_whole_no_metaop",
         "rag_atomic_mcp", "rag_whole_mcp",
         "rag_atomic_no_metaop_mcp", "rag_whole_no_metaop_mcp")


MODES = (*MODES, NOQL_MODE, "rag_whole_noql_mcp")

def main():
    preset_parser = argparse.ArgumentParser(add_help=False)
    preset_parser.add_argument("--preset", choices=("python", "java"), default="python")
    preset, _ = preset_parser.parse_known_args()
    java = preset.preset == "java"
    default_prepared = ROOT / ("datasets/autochecker_pmd_java/prepared" if java else "datasets/ha_pilot_5/prepared")
    default_modes = ["rag_atomic_no_metaop_mcp", "rag_whole_no_metaop_mcp"] if java else [mode for mode in MODES if "_noql" not in mode]
    parser = argparse.ArgumentParser(description=__doc__, parents=[preset_parser])
    parser.add_argument("--csv", type=Path, default=default_prepared / "rules.csv" if java else ROOT / "datasets/ha_pilot_5.csv")
    parser.add_argument("--prepared-dir", type=Path, default=default_prepared)
    parser.add_argument("--model", default="gpt-5.6-luna",
                        help="Model ID supported by the configured provider")
    parser.add_argument("--agent", choices=("codex", "pi"), default="codex",
                        help="Agent backend (default: codex)")
    parser.add_argument("--max-iteration", type=int, default=5)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--row", type=int, help="One-based CSV example index (default: first)")
    selection.add_argument("--rows", type=int, nargs="+", help="One-based CSV example indices")
    selection.add_argument("--all", action="store_true", help="Run all CSV examples")
    parser.add_argument("--modes", nargs="+", choices=MODES, default=default_modes)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--stream-logs", action="store_true", help="Also print task logs to the terminal")
    parser.add_argument("--use-codeql-compile-mcp", action="store_true",
                        help=argparse.SUPPRESS)
    parser.add_argument("--workers", type=int, default=1, help="Concurrent examples; iterations within each example remain sequential")
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("--workers must be positive")
    if args.max_iteration < 0:
        parser.error("--max-iteration must be non-negative (0 means until success)")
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
    if java and not args.dry_run:
        from check_java_knowledge import check_java_knowledge
        check_java_knowledge(any("_no_metaop" not in m for m in args.modes))
    output = (args.output_dir or ROOT / "output" / ("pilot_first_" + datetime.now().strftime("%Y%m%d_%H%M%S"))).resolve()
    env = dict(os.environ)
    env['EXPERIMENT_OUTPUT_ROOT'] = str(output)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    env.setdefault("CODEQL_METAOP_COLLECTION", "codeql_python_metaops")
    summaries = []
    def run_selected(entry):
        index, rule_id, task = entry
        run_output = output if len(selected) == 1 else output / rule_id
        return run_example(args, index, rule_id, task, run_output, env)

    def record(rows):
        summaries.extend(rows)
        if not args.dry_run:
            target = output / "summary.json"
            temporary = output / "summary.json.tmp"
            temporary.write_text(json.dumps(summaries, ensure_ascii=False, indent=2), encoding="utf-8")
            temporary.replace(target)

    if args.workers == 1 or args.dry_run or len(selected) == 1:
        for entry in selected:
            record(run_selected(entry))
    else:
        with ThreadPoolExecutor(max_workers=args.workers) as executor:
            futures = [executor.submit(run_selected, entry) for entry in selected]
            for future in as_completed(futures):
                record(future.result())
    return int(any(r["exit_code"] != 0 or not r["status"].get("success")
                   for r in summaries if not r["status"].get("ast_skipped")))


def run_example(args, index, rule_id, task, output, env):
    budget = args.max_iteration if args.max_iteration > 0 else "until-success"
    print(f"Example {index}: {rule_id}; modes={len(args.modes)}; iterations<={budget}", flush=True)
    summaries = []
    for mode in args.modes:
        command = [sys.executable, str(ROOT / "src/ql_agent.py"), "--task", str(task),
                   "--agent", args.agent, "--model", args.model, "--ablation-mode", mode,
                   "--max-iteration", str(args.max_iteration), "--no-cache-phase-output",
                   "--output-dir", str(output / mode),
                   "--use-codeql-compile-mcp"]
        if args.dry_run:
            print(subprocess.list2cmdline(command))
            continue
        output.mkdir(parents=True, exist_ok=True)
        print(f"Running {mode}...", flush=True)
        with (output / f"{mode}.log").open("w", encoding="utf-8") as log:
            if args.stream_logs:
                process = subprocess.Popen(command, cwd=ROOT, env=env, stdout=subprocess.PIPE,
                                           stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
                for line in process.stdout:
                    log.write(line)
                    log.flush()
                    print(line, end="", flush=True)
                result = subprocess.CompletedProcess(command, process.wait())
            else:
                result = subprocess.run(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
        statuses = sorted((output / mode).glob("*/run_status.json"), key=lambda p: p.stat().st_mtime)
        status = json.loads(statuses[-1].read_text(encoding="utf-8")) if statuses else {}
        if "AST_SKIP:" in str(status.get("error")):
            status["ast_skipped"] = True
            print(f"Skipped {rule_id}: {status['error']}", flush=True)
        summaries.append({"mode": mode, "rule_id": rule_id, "exit_code": result.returncode,
                          "status": status, "log": str(output / f"{mode}.log")})
        (output / "summary.json").write_text(json.dumps(summaries, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Finished {mode}: exit={result.returncode}; summary={output / 'summary.json'}", flush=True)
    return summaries


if __name__ == "__main__":
    raise SystemExit(main())
