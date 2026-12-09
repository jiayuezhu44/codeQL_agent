#!/usr/bin/env python3
"""Curate the latest valid Java QLCoder and Ours MetaOp experiment results."""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import shutil
import statistics
from datetime import datetime
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = REPO_ROOT / "output/token/java-latest"
TASK_INDEX = REPO_ROOT / "output/token/curated-20261206-185441/java-qlcoder/index.json"
METHODS = ("qlcoder", "ours_metaop")
NETWORK_PATTERN = re.compile(
    r"OpenAIConnectionError|RemoteProtocolError|APIConnectionError|Connection reset|timed out",
    re.IGNORECASE,
)


def readable_path(path: Path) -> str:
    value = str(path.resolve())
    if os.name == "nt" and not value.startswith("\\\\?\\"):
        return "\\\\?\\" + value
    return value


def read_json(path: Path) -> dict[str, Any]:
    with open(readable_path(path), "r", encoding="utf-8") as handle:
        return json.load(handle)


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    with open(readable_path(path), "r", encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def task_universe() -> list[str]:
    return [item["task_id"] for item in read_json(TASK_INDEX)]


def result_candidates(task_id: str, method: str) -> list[Path]:
    pattern = f"*/java/{method}/{task_id}/result.json"
    return sorted((REPO_ROOT / "output/token").glob(pattern), key=lambda path: path.stat().st_mtime)


def validate_result(path: Path) -> tuple[bool, list[str]]:
    result = read_json(path)
    reasons = []
    if result.get("status") not in {"success", "exhausted"}:
        reasons.append(f"non-terminal status {result.get('status')!r}")
    if result.get("error"):
        reasons.append(f"result error: {result['error']}")
    if result.get("usage_complete") is False:
        reasons.append("result token usage incomplete")
    events_path = path.parent / "events.jsonl"
    if not events_path.exists():
        reasons.append("events.jsonl missing")
    else:
        incomplete = [event for event in read_jsonl(events_path)
                      if event.get("event") in {"candidate", "usage"}
                      and event.get("usage_complete") is False]
        if incomplete:
            reasons.append(f"{len(incomplete)} incomplete usage events")
    return not reasons, reasons


def choose_latest(task_id: str, method: str) -> tuple[Path, list[dict[str, Any]]]:
    alternatives = []
    selected = None
    for path in result_candidates(task_id, method):
        valid, reasons = validate_result(path)
        result = read_json(path)
        alternatives.append({
            "source": str(path),
            "modified": datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec="seconds"),
            "status": result.get("status"),
            "success": bool(result.get("success")),
            "valid_terminal_result": valid,
            "rejection_reasons": reasons,
        })
        if valid:
            selected = path
    if selected is None:
        raise RuntimeError(f"No valid terminal result for {method}/{task_id}")
    return selected, alternatives


def evaluation_for_candidate(task_dir: Path, event: dict[str, Any]) -> dict[str, Any] | None:
    attempt = event.get("attempt")
    query_path = str(event.get("query_path") or "").replace("\\", "/")
    if attempt is None or not query_path:
        return None
    relative = query_path.removeprefix("/results/")
    results_dir = task_dir / Path(relative).parent
    combined = results_dir / f"evaluation_iter_{int(attempt)}_QLCoder.json"
    if os.path.exists(readable_path(combined)):
        return read_json(combined)

    # The original QLCoder workflow writes one evaluation file per revision,
    # rather than the paired evaluation JSON emitted by our wrapper.
    query_stem = Path(query_path).stem
    pairs = (
        (
            results_dir / f"{query_stem}_vulnerable_iter_{int(attempt)}_results_eval.json",
            results_dir / f"{query_stem}_fixed_iter_{int(attempt)}_results_eval.json",
        ),
        (
            results_dir / f"{query_stem}_vulnerable_results_eval.json",
            results_dir / f"{query_stem}_fixed_results_eval.json",
        ),
    )
    for vulnerable, fixed in pairs:
        if (os.path.exists(readable_path(vulnerable))
                and os.path.exists(readable_path(fixed))):
            return {"vulnerable": read_json(vulnerable), "fixed": read_json(fixed)}
    return None


def candidate_sample_outcomes(evaluation: dict[str, Any] | None) -> dict[str, int] | None:
    if not evaluation:
        return None
    vulnerable = evaluation.get("vulnerable", {})
    fixed = evaluation.get("fixed", {})
    vulnerable_correct = int(vulnerable.get("num_tp_results_method", 0) > 0)
    fixed_correct = int(fixed.get("recall_method") is False)
    return {
        "vulnerable_correct": vulnerable_correct,
        "fixed_correct": fixed_correct,
        "sample_correct": vulnerable_correct + fixed_correct,
    }


def network_markers(task_dir: Path) -> list[str]:
    log = task_dir / "console.log"
    if not log.exists():
        return []
    markers = []
    with open(readable_path(log), "r", encoding="utf-8", errors="replace") as handle:
        for number, line in enumerate(handle, 1):
            if NETWORK_PATTERN.search(line):
                markers.append(f"line {number}: {line.strip()[:300]}")
    return markers


def normalize_task(method: str, task_id: str, result_path: Path) -> dict[str, Any]:
    task_dir = result_path.parent
    result = read_json(result_path)
    events = read_jsonl(task_dir / "events.jsonl")
    candidates = [event for event in events if event.get("event") == "candidate"]
    valid_sample_scores = []
    candidate_rows = []
    for event in candidates:
        evaluation = evaluation_for_candidate(task_dir, event)
        outcomes = candidate_sample_outcomes(evaluation)
        sample_correct = outcomes["sample_correct"] if outcomes else None
        if sample_correct is not None:
            valid_sample_scores.append((int(event.get("attempt") or 0), sample_correct))
        candidate_rows.append({
            "attempt": event.get("attempt"),
            "success": bool(event.get("success")),
            "tokens": event.get("total_tokens") or event.get("observed_total_tokens"),
            "elapsed_seconds": event.get("elapsed_seconds"),
            "usage_complete": event.get("usage_complete", True),
            "compilation_successful": bool(event.get("compilation_successful")),
            "evaluation_error": event.get("evaluation_error"),
            "sample_correct": sample_correct,
            "vulnerable_correct": outcomes["vulnerable_correct"] if outcomes else None,
            "fixed_correct": outcomes["fixed_correct"] if outcomes else None,
        })
    first = result.get("first_success") or {}
    markers = network_markers(task_dir)
    return {
        "method": method,
        "task_id": task_id,
        "status": result.get("status"),
        "success": bool(result.get("success")),
        "max_rounds": result.get("max_rounds"),
        "round_unit": result.get("round_unit"),
        "first_success_attempt": first.get("attempt"),
        "first_success_tokens": first.get("total_tokens") or first.get("observed_total_tokens"),
        "first_success_seconds": first.get("elapsed_seconds"),
        "candidate_count": len(candidates),
        "compile_passes": sum(bool(row.get("compilation_successful")) for row in candidates),
        "compile_failures": sum(not bool(row.get("compilation_successful")) for row in candidates),
        "total_tokens": result.get("total_tokens") or result.get("observed_total_tokens"),
        "elapsed_seconds": result.get("elapsed_seconds"),
        "usage_complete": result.get("usage_complete", True),
        "result_error": result.get("error"),
        "final_sample_correct": valid_sample_scores[-1][1] if valid_sample_scores else None,
        "sample_count": 2,
        "network_marker_count": len(markers),
        "network_markers": markers,
        "source_batch": task_dir.parents[2].name,
        "source": str(result_path),
        "candidates": candidate_rows,
    }


def mean_median(values: list[float | int]) -> dict[str, float | int | None]:
    clean = [value for value in values if value is not None]
    if not clean:
        return {"mean": None, "median": None}
    return {"mean": statistics.mean(clean), "median": statistics.median(clean)}


def metric_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    success_rows = [row for row in rows if row["success"]]
    cumulative = []
    for round_number in range(1, 16):
        rule_success = sum(
            row["first_success_attempt"] is not None and row["first_success_attempt"] <= round_number
            for row in rows
        )
        sample_correct = 0
        for row in rows:
            eligible = [candidate for candidate in row["candidates"]
                        if candidate["attempt"] is not None
                        and candidate["attempt"] <= round_number
                        and candidate["sample_correct"] is not None]
            if eligible:
                sample_correct += eligible[-1]["sample_correct"]
        cumulative.append({
            "round": round_number,
            "rule_success": rule_success,
            "rule_success_rate": rule_success / len(rows),
            "sample_correct": sample_correct,
            "sample_count": len(rows) * 2,
            "sample_accuracy": sample_correct / (len(rows) * 2),
        })
    return {
        "tasks": len(rows),
        "success": len(success_rows),
        "success_rate": len(success_rows) / len(rows),
        "exhausted": sum(row["status"] == "exhausted" for row in rows),
        "final_sample_correct": sum(row["final_sample_correct"] or 0 for row in rows),
        "final_sample_count": len(rows) * 2,
        "first_success_round": mean_median([row["first_success_attempt"] for row in success_rows]),
        "successful_task_tokens": mean_median([row["first_success_tokens"] for row in success_rows]),
        "all_task_tokens": {
            **mean_median([row["total_tokens"] for row in rows]),
            "total": sum(row["total_tokens"] for row in rows),
        },
        "successful_task_seconds": mean_median([row["first_success_seconds"] for row in success_rows]),
        "all_task_seconds": {
            **mean_median([row["elapsed_seconds"] for row in rows]),
            "total": sum(row["elapsed_seconds"] for row in rows),
        },
        "candidate_count": {
            **mean_median([row["candidate_count"] for row in rows]),
            "total": sum(row["candidate_count"] for row in rows),
        },
        "compile_passes": sum(row["compile_passes"] for row in rows),
        "compile_failures": sum(row["compile_failures"] for row in rows),
        "network_marker_count": sum(row["network_marker_count"] for row in rows),
        "incomplete_usage_tasks": sum(not row["usage_complete"] for row in rows),
        "cumulative_by_round": cumulative,
    }


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    fields = [
        "method", "task_id", "status", "success", "max_rounds", "round_unit",
        "first_success_attempt", "first_success_tokens", "first_success_seconds",
        "candidate_count", "compile_passes", "compile_failures", "total_tokens",
        "elapsed_seconds", "final_sample_correct", "sample_count", "usage_complete",
        "network_marker_count", "source_batch", "source",
    ]
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_round_csv(path: Path, summaries: dict[str, Any]) -> None:
    fields = ["method", "round", "rule_success", "rule_success_rate", "sample_correct", "sample_count", "sample_accuracy"]
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for method in METHODS:
            for row in summaries[method]["cumulative_by_round"]:
                writer.writerow({"method": method, **row})


def fmt_pair(pair: dict[str, Any], digits: int = 2) -> str:
    return f"{pair['mean']:.{digits}f} / {pair['median']:.{digits}f}"


def write_markdown(path: Path, payload: dict[str, Any]) -> None:
    summaries = payload["summary"]
    source_counts = {
        method: {
            batch: sum(row["method"] == method and row["source_batch"] == batch
                       for row in payload["tasks"])
            for batch in sorted({row["source_batch"] for row in payload["tasks"]
                                 if row["method"] == method})
        }
        for method in METHODS
    }
    lines = [
        "# Java 最新有效结果汇总",
        "",
        f"生成时间：{payload['generated_at']}",
        "",
        "## 结果选择规则",
        "",
        "对每种方法的 20 个 CVE，选择时间最新、已经进入终态、没有结果级错误且 Token 记录完整的结果。"
        "更早的补跑、失败或不完整尝试保留在 `source_audit.json`，但不进入统计。",
        "",
        "## 完整性与最终结果",
        "",
        "| 方法 | 终态任务 | 成功规则 | 15轮耗尽 | 正确样本 | 网络/基础设施异常 | Token不完整 |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for method, label in (("qlcoder", "QLCoder"), ("ours_metaop", "Ours MetaOp")):
        item = summaries[method]
        lines.append(
            f"| {label} | {item['tasks']}/20 | {item['success']}/20 ({item['success_rate']:.1%}) "
            f"| {item['exhausted']} | {item['final_sample_correct']}/{item['final_sample_count']} "
            f"({item['final_sample_correct']/item['final_sample_count']:.1%}) | {item['network_marker_count']} "
            f"| {item['incomplete_usage_tasks']} |"
        )
    lines.extend([
        "",
        "样本指标按每个 CVE 的 vulnerable/fixed 配对样本统计，共 40 个样本。",
        "",
        "## 入选结果来源",
        "",
        "| 方法 | 批次 | 入选任务数 |",
        "|---|---|---:|",
    ])
    for method, label in (("qlcoder", "QLCoder"), ("ours_metaop", "Ours MetaOp")):
        for batch, count in source_counts[method].items():
            lines.append(f"| {label} | `{batch}` | {count} |")
    lines.extend([
        "",
        "## 效率汇总",
        "",
        "表中成对数值均为均值 / 中位数。成功任务指标只统计首次成功的任务；全部任务指标保留 15 轮仍失败的任务。",
        "",
        "| Metric | QLCoder | Ours MetaOp |",
        "|---|---:|---:|",
        f"| First-success round | {fmt_pair(summaries['qlcoder']['first_success_round'])} | {fmt_pair(summaries['ours_metaop']['first_success_round'])} |",
        f"| Successful task Token | {fmt_pair(summaries['qlcoder']['successful_task_tokens'], 0)} | {fmt_pair(summaries['ours_metaop']['successful_task_tokens'], 0)} |",
        f"| All-task Token | {fmt_pair(summaries['qlcoder']['all_task_tokens'], 0)} | {fmt_pair(summaries['ours_metaop']['all_task_tokens'], 0)} |",
        f"| All-task total Token | {summaries['qlcoder']['all_task_tokens']['total']:,} | {summaries['ours_metaop']['all_task_tokens']['total']:,} |",
        f"| Successful task seconds | {fmt_pair(summaries['qlcoder']['successful_task_seconds'])} | {fmt_pair(summaries['ours_metaop']['successful_task_seconds'])} |",
        f"| All-task total minutes | {summaries['qlcoder']['all_task_seconds']['total']/60:.2f} | {summaries['ours_metaop']['all_task_seconds']['total']/60:.2f} |",
        f"| Candidate compile pass/fail | {summaries['qlcoder']['compile_passes']}/{summaries['qlcoder']['compile_failures']} | {summaries['ours_metaop']['compile_passes']}/{summaries['ours_metaop']['compile_failures']} |",
        "",
        "## 分轮累计结果",
        "",
        "| Round | QLCoder rules | QLCoder samples | Ours rules | Ours samples |",
        "|---:|---:|---:|---:|---:|",
    ])
    ql_rounds = {row["round"]: row for row in summaries["qlcoder"]["cumulative_by_round"]}
    ours_rounds = {row["round"]: row for row in summaries["ours_metaop"]["cumulative_by_round"]}
    for round_number in (1, 3, 5, 10, 15):
        ql = ql_rounds[round_number]
        ours = ours_rounds[round_number]
        lines.append(
            f"| {round_number} | {ql['rule_success']}/20 ({ql['rule_success_rate']:.1%}) "
            f"| {ql['sample_correct']}/40 ({ql['sample_accuracy']:.1%}) "
            f"| {ours['rule_success']}/20 ({ours['rule_success_rate']:.1%}) "
            f"| {ours['sample_correct']}/40 ({ours['sample_accuracy']:.1%}) |"
        )
    failed = {method: [row["task_id"] for row in payload["tasks"] if row["method"] == method and not row["success"]]
              for method in METHODS}
    lines.extend([
        "",
        "## 最终未成功的 CVE",
        "",
        f"- QLCoder ({len(failed['qlcoder'])}): {', '.join(failed['qlcoder'])}",
        f"- Ours MetaOp ({len(failed['ours_metaop'])}): {', '.join(failed['ours_metaop'])}",
        "",
        "Ours 的 `CVE-2025-52888` 使用后来成功的补跑结果。更早的接口参数错误尝试已排除，但仍保留在审计文件中。",
    ])
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    tasks = task_universe()
    normalized = []
    audit: dict[str, Any] = {method: {} for method in METHODS}
    for method in METHODS:
        method_dir = output / method
        method_dir.mkdir(parents=True, exist_ok=True)
        index = []
        for task_id in tasks:
            selected, alternatives = choose_latest(task_id, method)
            row = normalize_task(method, task_id, selected)
            if row["final_sample_correct"] is None:
                raise RuntimeError(f"Missing final paired-sample evaluation for {method}/{task_id}")
            normalized.append(row)
            audit[method][task_id] = {"selected": str(selected), "alternatives": alternatives}
            snapshot_dir = method_dir / task_id
            snapshot_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(readable_path(selected), snapshot_dir / "result.json")
            shutil.copy2(readable_path(selected.parent / "events.jsonl"), snapshot_dir / "events.jsonl")
            index.append({
                "task_id": task_id,
                "status": row["status"],
                "success": row["success"],
                "source": row["source"],
                "snapshot": str(snapshot_dir / "result.json"),
            })
        (method_dir / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    summaries = {method: metric_summary([row for row in normalized if row["method"] == method]) for method in METHODS}
    common_success = sorted(
        {row["task_id"] for row in normalized if row["method"] == "qlcoder" and row["success"]}
        & {row["task_id"] for row in normalized if row["method"] == "ours_metaop" and row["success"]}
    )
    payload = {
        "schema_version": 1,
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "selection_policy": "latest valid terminal result per method and CVE",
        "task_count": len(tasks),
        "common_success_count": len(common_success),
        "common_success_tasks": common_success,
        "summary": summaries,
        "tasks": normalized,
    }
    (output / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (output / "source_audit.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_csv(output / "per_task.csv", normalized)
    write_round_csv(output / "per_round.csv", summaries)
    write_markdown(output / "README.md", payload)
    print(f"Curated {len(normalized)} method/task results into {output}")
    print(f"QLCoder: {summaries['qlcoder']['success']}/20 success")
    print(f"Ours MetaOp: {summaries['ours_metaop']['success']}/20 success")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
