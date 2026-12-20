#!/usr/bin/env python3
"""Merge AutoChecker continuations and generate the Python table and figures."""

from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
from typing import Any

from plot_python_token_budget_curves import load_auto, load_ours, task_sample_count


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BASELINE = ROOT / "output/token/first-success-all-20261204-151039-063732/python/autochecker_metaop"
DEFAULT_OURS = ROOT / "output/token/curated-20261206-185441/python-ours_metaop/index.json"


def image_python() -> Path:
    try:
        import PIL  # noqa: F401
        return Path(sys.executable)
    except ImportError:
        roots = sorted(Path("C:/Program Files/WindowsApps").glob(
            "OpenAI.CodexPrimaryRuntime.v*/dependencies/python/python.exe"
        ), reverse=True)
        if not roots:
            raise RuntimeError("No Python runtime with Pillow is available for PNG generation")
        return roots[0]


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def observed_tokens(result: dict[str, Any]) -> int:
    value = result.get("observed_total_tokens", result.get("total_tokens"))
    if value is None:
        raise ValueError(f"Missing observed Token total: {result.get('task_id')}")
    return int(value)


def forward_filled_tokens(task_dir: Path) -> tuple[int, dict[int, int], int, int]:
    """Fill a missing call with the preceding known per-call Token cost."""
    cumulative = 0
    last_known = None
    missing_calls = 0
    imputed_tokens = 0
    candidate_totals = {}
    events = (task_dir / "events.jsonl").read_text(encoding="utf-8").splitlines()
    for line in events:
        event = json.loads(line)
        if event.get("event") == "usage":
            value = int(event.get("total_tokens") or 0)
            if value <= 0:
                if last_known is None:
                    raise ValueError(
                        f"Cannot forward-fill the first missing Token call: {task_dir.name}"
                    )
                value = last_known
                missing_calls += 1
                imputed_tokens += value
            else:
                last_known = value
            cumulative += value
        elif event.get("event") == "candidate":
            index = event.get("candidate_index") or event.get("attempt")
            if index is not None:
                candidate_totals[int(index)] = cumulative
    return cumulative, candidate_totals, missing_calls, imputed_tokens


def build_merged_index(baseline_root: Path, continuation_batches: list[Path], output: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    selected_by_task = {}
    replacements = []
    baseline_total = 0
    for baseline_task in sorted(path for path in baseline_root.iterdir() if path.is_dir()):
        baseline_result_path = baseline_task / "result.json"
        if not baseline_result_path.is_file():
            continue
        baseline = read_json(baseline_result_path)
        baseline_total += observed_tokens(baseline)
        selected_by_task[baseline_task.name] = baseline_result_path
    if len(selected_by_task) != 29:
        raise RuntimeError(f"Expected 29 AutoChecker rules, found {len(selected_by_task)}")
    for continuation_batch in continuation_batches:
        continuation_root = continuation_batch / "python/autochecker_metaop"
        for task_id, selected in list(selected_by_task.items()):
            candidate = continuation_root / task_id / "result.json"
            if not candidate.is_file():
                continue
            previous = read_json(selected)
            current = read_json(candidate)
            if current.get("status") not in ("success", "exhausted"):
                raise RuntimeError(f"Continuation is not a valid terminal result: {candidate}")
            if int(current.get("candidate_count") or 0) < int(previous.get("candidate_count") or 0):
                raise RuntimeError(f"Continuation lost candidate history: {candidate}")
            selected_by_task[task_id] = candidate
            replacements.append({
                "task_id": task_id,
                "batch": str(continuation_batch.resolve()),
                "before": str(selected.resolve()),
                "after": str(candidate.resolve()),
                "before_status": previous.get("status"),
                "after_status": current.get("status"),
                "before_tokens": observed_tokens(previous),
                "after_tokens": observed_tokens(current),
            })
    entries = [
        {"task_id": task_id, "source": str(selected.resolve())}
        for task_id, selected in sorted(selected_by_task.items())
    ]
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(entries, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    selected_total = sum(observed_tokens(read_json(Path(item["source"]))) for item in entries)
    audit = {
        "baseline_root": str(baseline_root.resolve()),
        "continuation_batches": [str(path.resolve()) for path in continuation_batches],
        "baseline_observed_tokens": baseline_total,
        "selected_observed_tokens": selected_total,
        "replacement_count": len(replacements),
        "replacements": replacements,
    }
    return entries, audit


def merge_index_continuations(
    baseline_index: Path,
    continuation_batches: list[Path],
    method: str,
    output: Path,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Replace selected results in an existing 29-rule index with continuations."""
    baseline_entries = read_json(baseline_index)
    selected_by_task = {
        str(item["task_id"]): Path(item["source"]).resolve()
        for item in baseline_entries
    }
    if len(selected_by_task) != 29:
        raise RuntimeError(f"Expected 29 indexed rules, found {len(selected_by_task)}")

    replacements = []
    baseline_total = sum(
        observed_tokens(read_json(result_path))
        for result_path in selected_by_task.values()
    )
    for continuation_batch in continuation_batches:
        continuation_root = continuation_batch / "python" / method
        for task_id, selected in list(selected_by_task.items()):
            candidate = continuation_root / task_id / "result.json"
            if not candidate.is_file():
                continue
            previous = read_json(selected)
            current = read_json(candidate)
            if current.get("status") not in ("success", "exhausted"):
                raise RuntimeError(f"Continuation is not a valid terminal result: {candidate}")
            if int(current.get("candidate_count") or 0) < int(previous.get("candidate_count") or 0):
                raise RuntimeError(f"Continuation lost candidate history: {candidate}")
            selected_by_task[task_id] = candidate.resolve()
            replacements.append({
                "task_id": task_id,
                "batch": str(continuation_batch.resolve()),
                "before": str(selected),
                "after": str(candidate.resolve()),
                "before_status": previous.get("status"),
                "after_status": current.get("status"),
                "before_tokens": observed_tokens(previous),
                "after_tokens": observed_tokens(current),
            })

    entries = [
        {"task_id": task_id, "source": str(selected)}
        for task_id, selected in sorted(selected_by_task.items())
    ]
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(entries, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    selected_total = sum(observed_tokens(read_json(Path(item["source"]))) for item in entries)
    return entries, {
        "baseline_index": str(baseline_index.resolve()),
        "continuation_batches": [str(path.resolve()) for path in continuation_batches],
        "baseline_observed_tokens": baseline_total,
        "selected_observed_tokens": selected_total,
        "replacement_count": len(replacements),
        "replacements": replacements,
    }


def pair(values: list[float]) -> dict[str, float]:
    if not values:
        raise ValueError("Cannot summarize an empty value list")
    return {"mean": statistics.mean(values), "median": statistics.median(values)}


def candidate_round(candidate: dict[str, Any]) -> int:
    value = candidate.get("attempt") or candidate.get("candidate_index") or candidate.get("index")
    if value is None:
        raise ValueError("Candidate has no round/index")
    return int(value)


def method_records(index: Path, ours: bool) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    traces, notes = load_ours(index) if ours else load_auto(index)
    records = []
    for task_id, trace in sorted(traces.items()):
        result_path = Path(trace["source"])
        result = read_json(result_path)
        filled_total, filled_candidates, missing_calls, imputed_tokens = forward_filled_tokens(
            result_path.parent
        )
        candidates = sorted(trace["candidates"], key=lambda row: (int(row["token"]), int(row["index"])))
        valid = [row for row in candidates if row.get("valid") and row.get("correct") is not None]
        if not valid:
            raise ValueError(f"No valid sample evaluation: {task_id}")
        samples = task_sample_count(trace)
        first = result.get("first_success")
        records.append({
            "task_id": task_id,
            "source": str(result_path.resolve()),
            "success": bool(result.get("success")),
            "sample_count": samples,
            "sample_correct": int(valid[-1]["correct"]),
            "first_round": candidate_round(first) if first else None,
            "all_rounds": int(result.get("candidate_count") or len(candidates)),
            "first_tokens": filled_candidates[candidate_round(first)] if first else None,
            "all_tokens": filled_total,
            "observed_tokens": observed_tokens(result),
            "missing_token_calls": missing_calls,
            "imputed_tokens": imputed_tokens,
            "first_seconds": float(first["elapsed_seconds"]) if first else None,
            "all_seconds": float(result.get("elapsed_seconds") or 0),
            "usage_complete": bool(result.get("usage_complete")),
            "max_rounds": int(result.get("max_rounds") or 0),
        })
    if len(records) != 29 or sum(row["sample_count"] for row in records) != 222:
        raise RuntimeError("Python report does not contain the expected 29 rules / 222 samples")
    return records, {"loader_notes": notes}


def metrics(records: list[dict[str, Any]]) -> dict[str, Any]:
    success = [row for row in records if row["success"]]

    def weighted_raw(field: str, selected: list[dict[str, Any]]) -> list[float]:
        return [float(row[field]) for row in selected for _ in range(row["sample_count"])]

    def normalized(field: str, selected: list[dict[str, Any]]) -> list[float]:
        return [float(row[field]) / row["sample_count"] for row in selected for _ in range(row["sample_count"])]

    return {
        "rules": {
            "count": len(records),
            "success_count": len(success),
            "sample_correct_count": sum(row["sample_correct"] for row in records),
            "success_rounds": pair([float(row["first_round"]) for row in success]),
            "success_rounds_total": sum(row["first_round"] for row in success),
            "all_rounds": pair([float(row["all_rounds"]) for row in records]),
            "all_rounds_total": sum(row["all_rounds"] for row in records),
            "success_seconds": pair([row["first_seconds"] for row in success]),
            "success_seconds_total": sum(row["first_seconds"] for row in success),
            "all_seconds": pair([row["all_seconds"] for row in records]),
            "all_seconds_total": sum(row["all_seconds"] for row in records),
            "success_tokens": pair([float(row["first_tokens"]) for row in success]),
            "success_tokens_total": sum(row["first_tokens"] for row in success),
            "all_tokens": pair([float(row["all_tokens"]) for row in records]),
            "all_tokens_total": sum(row["all_tokens"] for row in records),
        },
        "samples": {
            "count": sum(row["sample_count"] for row in records),
            "success_count": sum(row["sample_correct"] for row in records),
            "success_rule_sample_count": sum(row["sample_count"] for row in success),
            "success_rounds": pair(weighted_raw("first_round", success)),
            "success_rounds_total": sum(row["first_round"] for row in success),
            "all_rounds": pair(weighted_raw("all_rounds", records)),
            "all_rounds_total": sum(row["all_rounds"] for row in records),
            "success_seconds": pair(normalized("first_seconds", success)),
            "success_seconds_total": sum(row["first_seconds"] for row in success),
            "all_seconds": pair(normalized("all_seconds", records)),
            "all_seconds_total": sum(row["all_seconds"] for row in records),
            "success_tokens": pair(normalized("first_tokens", success)),
            "success_tokens_total": sum(row["first_tokens"] for row in success),
            "all_tokens": pair(normalized("all_tokens", records)),
            "all_tokens_total": sum(row["all_tokens"] for row in records),
        },
        "usage_complete": all(row["usage_complete"] for row in records),
        "incomplete_usage_tasks": [row["task_id"] for row in records if not row["usage_complete"]],
        "max_rounds": max(row["max_rounds"] for row in records),
    }


def fmt_pair(value: dict[str, float], token: bool = False) -> str:
    if token:
        return f"{value['mean']:,.2f} / {value['median']:,.2f}"
    return f"{value['mean']:.2f} / {value['median']:.2f}"


def table_rows(all_metrics: dict[str, Any], common_rules: int, common_samples: int) -> list[dict[str, str]]:
    headers = ("Ours（规则）", "Ours（样本）", "Auto（规则）", "Auto（样本）")
    rows = []

    def values(path: str, formatter) -> list[str]:
        answer = []
        for method in ("ours", "auto"):
            for level in ("rules", "samples"):
                value: Any = all_metrics[method][level]
                for part in path.split("."):
                    value = value[part]
                answer.append(formatter(value))
        return answer

    def add(dimension: str, obj: str, view: str, metric: str, data: list[str]) -> None:
        row = {"评价维度": dimension, "核心对象": obj, "统计视角": view, "具体指标": metric}
        row.update(dict(zip(headers, data)))
        rows.append(row)

    rates = []
    for method in ("ours", "auto"):
        rule = all_metrics[method]["rules"]
        sample = all_metrics[method]["samples"]
        rates += [f"{rule['success_count']}/{rule['count']} ({rule['success_count']/rule['count']:.1%})",
                  f"{sample['success_count']}/{sample['count']} ({sample['success_count']/sample['count']:.1%})"]
    add("有效性", "任务", "整体", "最终累计成功率", rates)
    add("", "", "", "最终成功任务数", values("success_count", str))
    add("", "", "", "共同成功任务数", [str(common_rules), str(common_samples), str(common_rules), str(common_samples)])
    add("轮次效率", "成功任务", "平均", "平均候选序号（均值 / 中位数）", values("success_rounds", fmt_pair))
    add("", "成功任务", "累计", "累计候选序号", values("success_rounds_total", lambda x: f"{x:,}"))
    add("", "全部任务（含失败）", "平均", "候选数量（均值 / 中位数）", values("all_rounds", fmt_pair))
    add("", "全部任务（含失败）", "累计", "累计候选数量", values("all_rounds_total", lambda x: f"{x:,}"))
    add("时间效率", "成功任务", "平均", "单任务耗时（均值 / 中位数）", values("success_seconds", lambda x: fmt_pair({"mean": x["mean"]/60, "median": x["median"]/60}) + " min"))
    add("", "成功任务", "累计", "成功任务总耗时", values("success_seconds_total", lambda x: f"{x/60:.2f} min"))
    add("", "全部任务（含失败）", "平均", "单任务耗时（均值 / 中位数）", values("all_seconds", lambda x: fmt_pair({"mean": x["mean"]/60, "median": x["median"]/60}) + " min"))
    add("", "全部任务（含失败）", "累计", "全部任务总耗时", values("all_seconds_total", lambda x: f"{x/60:.2f} min"))
    add("Token效率", "成功任务", "平均", "单任务Token（均值 / 中位数）", values("success_tokens", lambda x: fmt_pair(x, True)))
    add("", "成功任务", "累计", "成功任务总Token", values("success_tokens_total", lambda x: f"{x:,.0f}"))
    add("", "全部任务（含失败）", "平均", "单任务Token（均值 / 中位数）", values("all_tokens", lambda x: fmt_pair(x, True)))
    add("", "全部任务（含失败）", "累计", "全部任务总Token", values("all_tokens_total", lambda x: f"{x:,.0f}"))
    return rows


def write_table(rows: list[dict[str, str]], output: Path, audit: dict[str, Any]) -> None:
    output.mkdir(parents=True, exist_ok=True)
    headers = list(rows[0])
    with (output / "comparison_table.csv").open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)
    lines = ["# Python Ours 与 AutoChecker 最新合并结果", "", "| " + " | ".join(headers) + " |",
             "|" + "|".join("---" for _ in headers) + "|"]
    lines += ["| " + " | ".join(row[key] for key in headers) + " |" for row in rows]
    lines += ["", "## 审计", "", "```json", json.dumps(audit, ensure_ascii=False, indent=2), "```", ""]
    (output / "comparison_table.md").write_text("\n".join(lines), encoding="utf-8")
    (output / "comparison_table.json").write_text(json.dumps({"rows": rows, "audit": audit}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-auto-root", type=Path, default=DEFAULT_BASELINE)
    parser.add_argument("--continuation-batch", type=Path, action="append", required=True)
    parser.add_argument("--ours-index", type=Path, default=DEFAULT_OURS)
    parser.add_argument("--ours-continuation-batch", type=Path, action="append", default=[])
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--skip-images", action="store_true")
    args = parser.parse_args()
    continuation_batches = [path.resolve() for path in args.continuation_batch]
    output = (args.output_dir or continuation_batches[-1] / "report").resolve()
    merged_index = output / "merged_autochecker_index.json"
    _, merge_audit = build_merged_index(
        args.baseline_auto_root.resolve(), continuation_batches, merged_index)
    selected_ours_index = args.ours_index.resolve()
    ours_merge_audit = None
    if args.ours_continuation_batch:
        selected_ours_index = output / "merged_ours_index.json"
        _, ours_merge_audit = merge_index_continuations(
            args.ours_index.resolve(),
            [path.resolve() for path in args.ours_continuation_batch],
            "ours_metaop",
            selected_ours_index,
        )
    ours_records, ours_notes = method_records(selected_ours_index, True)
    auto_records, auto_notes = method_records(merged_index, False)
    by_method = {"ours": ours_records, "auto": auto_records}
    all_metrics = {method: metrics(records) for method, records in by_method.items()}
    success_sets = {method: {row["task_id"] for row in records if row["success"]} for method, records in by_method.items()}
    common = success_sets["ours"] & success_sets["auto"]
    sample_counts = {row["task_id"]: row["sample_count"] for row in ours_records}
    audit = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "merge": merge_audit,
        "ours_index": str(selected_ours_index),
        "ours_merge": ours_merge_audit,
        "common_success_rules": sorted(common),
        "metrics": all_metrics,
        "loader_notes": {"ours": ours_notes, "auto": auto_notes},
        "token_note": "Observed totals include all recorded calls; incomplete usage tasks are lower bounds.",
        "round_note": "AutoChecker uses candidate sequence, not Ours outer-attempt semantics.",
    }
    rows = table_rows(all_metrics, len(common), sum(sample_counts[task] for task in common))
    write_table(rows, output, audit)
    command = None
    if not args.skip_images:
        command = [str(image_python()), str(ROOT / "scripts/generate_token_efficiency_schemes.py"),
                   "--python-auto", str(merged_index), "--python-ours", str(selected_ours_index),
                   "--output-dir", str(output / "token_efficiency"), "--languages", "python"]
        subprocess.run(command, check=True)
    (output / "report_manifest.json").write_text(json.dumps({
        "merged_index": str(merged_index),
        "table": [str(output / name) for name in ("comparison_table.md", "comparison_table.csv", "comparison_table.json")],
        "figures": [] if args.skip_images else [str(output / "token_efficiency/python" / f"scheme{number}.png") for number in (1, 2, 3)],
        "command": command,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Generated report:", output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
