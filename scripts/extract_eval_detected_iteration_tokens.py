#!/usr/bin/env python3
"""Extract per-iteration token usage for eval-detected from recorded events."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BATCH = ROOT / "output/token/first-success-all-20261204-151039-063732/python"


def read_events(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def usage_record(method: str, stage: str, iteration: int | None, calls: list[dict], candidate: dict | None) -> dict:
    input_tokens = sum(int(x.get("input_tokens") or 0) for x in calls)
    cached_tokens = sum(int(x.get("cached_input_tokens") or 0) for x in calls)
    output_tokens = sum(int(x.get("output_tokens") or 0) for x in calls)
    record = {
        "method": method,
        "stage": stage,
        "iteration": iteration,
        "llm_calls": len(calls),
        "input_tokens": input_tokens,
        "cached_input_tokens": cached_tokens,
        "uncached_input_tokens": input_tokens - cached_tokens,
        "output_tokens": output_tokens,
        "total_tokens": input_tokens + output_tokens,
    }
    if candidate:
        record.update({
            "candidate_index": candidate.get("candidate_index", candidate.get("attempt")),
            "success": candidate.get("success"),
            "cumulative_total_tokens": candidate.get("total_tokens"),
            "confusion_matrix": candidate.get("confusion_matrix"),
            "compilation_successful": candidate.get("compilation_successful"),
        })
    return record


def extract_ours(events: list[dict]) -> tuple[list[dict], list[dict]]:
    usages = [x for x in events if x.get("event") == "usage"]
    candidates = {int(x["attempt"]): x for x in events if x.get("event") == "candidate" and x.get("attempt") is not None}
    rows = []
    for call in usages:
        phase = str(call.get("phase", ""))
        iteration = int(phase.rsplit("_", 1)[1]) if phase.startswith("phase3_iter_") else None
        rows.append(usage_record("ours_atomic_rag", phase, iteration, [call], candidates.get(iteration)))
    return rows, usages


def extract_auto(events: list[dict]) -> tuple[list[dict], list[dict]]:
    rows: list[dict] = []
    raw_calls: list[dict] = []
    pending: list[dict] = []
    for event in events:
        if event.get("event") == "usage":
            pending.append(event)
            raw_calls.append(event)
        elif event.get("event") == "candidate":
            index = int(event.get("candidate_index") or len(rows) + 1)
            rows.append(usage_record("autochecker", "candidate", index, pending, event))
            pending = []
    if pending:
        rows.append(usage_record("autochecker", "post_candidate_usage", None, pending, None))
    return rows, raw_calls


def totals(calls: list[dict]) -> dict:
    inp = sum(int(x.get("input_tokens") or 0) for x in calls)
    cached = sum(int(x.get("cached_input_tokens") or 0) for x in calls)
    out = sum(int(x.get("output_tokens") or 0) for x in calls)
    return {
        "llm_calls": len(calls),
        "input_tokens": inp,
        "cached_input_tokens": cached,
        "uncached_input_tokens": inp - cached,
        "output_tokens": out,
        "total_tokens": inp + out,
    }


def write_csv(path: Path, rows: list[dict]) -> None:
    fields = [
        "method", "stage", "iteration", "candidate_index", "llm_calls",
        "input_tokens", "cached_input_tokens", "uncached_input_tokens",
        "output_tokens", "total_tokens", "cumulative_total_tokens", "success",
        "compilation_successful", "TP", "FP", "FN", "TN",
    ]
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            flat = {key: row.get(key) for key in fields}
            cm = row.get("confusion_matrix") or {}
            for key in ("TP", "FP", "FN", "TN"):
                flat[key] = cm.get(key)
            writer.writerow(flat)


def fmt(value: object) -> str:
    return "" if value is None else f"{int(value):,}" if isinstance(value, (int, float)) else str(value)


def markdown_table(rows: list[dict]) -> str:
    lines = [
        "| 阶段/候选 | LLM 调用 | 输入 Token | 其中缓存 | 非缓存输入 | 输出 Token | 本阶段总 Token | 累计 Token | 结果 |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|:---|",
    ]
    for row in rows:
        label = row["stage"] if row.get("iteration") is None else str(row["iteration"])
        cm = row.get("confusion_matrix")
        result = ""
        if row.get("success") is not None:
            result = "成功" if row["success"] else "未完全成功"
        if cm:
            result += f"; TP/FP/FN/TN={cm['TP']}/{cm['FP']}/{cm['FN']}/{cm['TN']}"
        lines.append(
            "| " + " | ".join([
                label, fmt(row["llm_calls"]), fmt(row["input_tokens"]),
                fmt(row["cached_input_tokens"]), fmt(row["uncached_input_tokens"]),
                fmt(row["output_tokens"]), fmt(row["total_tokens"]),
                fmt(row.get("cumulative_total_tokens")), result,
            ]) + " |"
        )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--batch-root", type=Path, default=DEFAULT_BATCH)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "output/token/eval-detected-iteration-tokens-20261214")
    args = parser.parse_args()

    ours_path = args.batch_root / "ours_metaop/eval-detected/events.jsonl"
    auto_path = args.batch_root / "autochecker_metaop/eval-detected/events.jsonl"
    ours_rows, ours_calls = extract_ours(read_events(ours_path))
    auto_rows, auto_calls = extract_auto(read_events(auto_path))

    payload = {
        "rule_id": "eval-detected",
        "task_file": str(ROOT / "datasets/ha_pilot_5/prepared/eval-detected/task.json"),
        "source_file": str(ROOT / "datasets/ha_pilot_5/prepared/eval-detected/source/eval-detected.py"),
        "source_batch": str(args.batch_root),
        "token_accounting": "total_tokens = input_tokens + output_tokens; cached_input_tokens is a subset of input_tokens",
        "ours_atomic_rag": {"summary": totals(ours_calls), "iterations": ours_rows, "raw_llm_calls": ours_calls},
        "autochecker": {"summary": totals(auto_calls), "candidate_iterations": auto_rows, "raw_llm_calls": auto_calls},
    }

    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "iteration_tokens.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    write_csv(args.output_dir / "iteration_tokens.csv", ours_rows + auto_rows)
    md = [
        "# eval-detected 逐轮 Token 统计",
        "",
        "输入 Token 已包含缓存 Token；总 Token = 输入 Token + 输出 Token，缓存 Token 不重复相加。",
        "",
        "## Ours atomic RAG",
        "",
        markdown_table(ours_rows),
        "",
        "## AutoChecker",
        "",
        "AutoChecker 的表按每次产出的候选 Checker 聚合；一次候选可能包含多次 LLM 调用。",
        "",
        markdown_table(auto_rows),
        "",
    ]
    (args.output_dir / "iteration_tokens.md").write_text("\n".join(md), encoding="utf-8")
    print(args.output_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
