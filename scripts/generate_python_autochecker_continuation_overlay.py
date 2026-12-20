#!/usr/bin/env python3
"""Generate Python scheme 1/2/3 figures with Ours and AutoChecker continuations."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from generate_token_efficiency_schemes import (
    compact,
    draw_scheme12,
    draw_scheme3,
    sampling_budgets,
    scheme2_data,
    scheme3_data,
    state_at_budget,
)
from plot_python_token_budget_curves import (
    load_auto,
    load_ours,
    read_json,
    read_jsonl,
    task_sample_count,
)
from report_python_autochecker_continuation import merge_index_continuations


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ORIGINAL = ROOT / "output/token/first-success-all-20261204-151039-063732/python/autochecker_metaop"
DEFAULT_CURRENT = ROOT / "output/token/autochecker-failed3-next15-90-20261211/report/merged_autochecker_index.json"
DEFAULT_OURS = ROOT / "output/token/curated-20261206-185441/python-ours_metaop/index.json"
DEFAULT_OURS_CONTINUATION = ROOT / "output/token/ours-failed2-plus15-20261210"
DEFAULT_OUTPUT = ROOT / "output/token/python-autochecker-continuation-overlay-20261212"


def fill_trace(trace: dict[str, Any]) -> tuple[dict[str, Any], dict[str, int]]:
    result_path = Path(trace["source"])
    cumulative = 0
    last_known = None
    exact = True
    missing_calls = 0
    imputed_tokens = 0
    candidate_tokens: dict[int, tuple[int, bool]] = {}
    cost_points: dict[int, bool] = {0: True}
    for event in read_jsonl(result_path.parent / "events.jsonl"):
        if event.get("event") == "usage":
            value = int(event.get("total_tokens") or 0)
            if value <= 0:
                if last_known is None:
                    raise ValueError(f"Cannot forward-fill first Token call: {result_path}")
                value = last_known
                exact = False
                missing_calls += 1
                imputed_tokens += value
            else:
                last_known = value
            cumulative += value
            cost_points[cumulative] = exact
        elif event.get("event") == "candidate":
            index = event.get("candidate_index") or event.get("attempt")
            if index is not None:
                candidate_tokens[int(index)] = (cumulative, exact)
                cost_points[cumulative] = exact

    candidates = []
    for source in trace["candidates"]:
        row = dict(source)
        index = int(row["index"])
        if index not in candidate_tokens:
            raise ValueError(f"Missing Token checkpoint: {result_path} candidate {index}")
        row["token"], row["token_exact"] = candidate_tokens[index]
        candidates.append(row)
    candidates.sort(key=lambda row: (int(row["token"]), int(row["index"])))
    enriched = dict(trace)
    enriched.update({
        "candidates": candidates,
        "sample_count": task_sample_count({**trace, "candidates": candidates}),
        "final_token": cumulative,
        "final_exact": exact,
        "cost_points": [
            {"token": token, "exact": cost_points[token]}
            for token in sorted(cost_points)
        ],
    })
    result = read_json(result_path)
    return enriched, {
        "observed_total": int(result.get("observed_total_tokens") or 0),
        "filled_total": cumulative,
        "missing_calls": missing_calls,
        "imputed_tokens": imputed_tokens,
    }


def fill_collection(traces: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    output, tasks = {}, {}
    for task_id, trace in traces.items():
        output[task_id], tasks[task_id] = fill_trace(trace)
    return output, {
        "observed_total": sum(row["observed_total"] for row in tasks.values()),
        "filled_total": sum(row["filled_total"] for row in tasks.values()),
        "missing_calls": sum(row["missing_calls"] for row in tasks.values()),
        "imputed_tokens": sum(row["imputed_tokens"] for row in tasks.values()),
        "tasks": tasks,
    }


def full_curve(traces: dict[str, Any]) -> list[dict[str, Any]]:
    return [state_at_budget(traces, budget, 29, 222) for budget in sampling_budgets(traces)]


def scheme1(curve: list[dict[str, Any]], traces: dict[str, Any]) -> list[dict[str, Any]]:
    maximum = max(int(trace["final_token"]) for trace in traces.values())
    return compact(
        [row for row in curve if int(row["budget"]) <= maximum],
        ("rule_success_count", "sample_correct_count"),
    )


def continuation_scheme1(current: list[dict[str, Any]], original: dict[str, Any]) -> list[dict[str, Any]]:
    start = None
    anchor = None
    for row in current:
        old = state_at_budget(original, int(row["budget"]), 29, 222)
        if (row["rule_success_count"], row["sample_correct_count"]) != (
            old["rule_success_count"], old["sample_correct_count"]
        ):
            start = int(row["budget"])
            anchor = {**old, "stage": "original_anchor"}
            break
    if start is None or anchor is None:
        return []
    rows = [anchor] + [
        {**row, "stage": "continuation"}
        for row in current if int(row["budget"]) >= start
    ]
    return compact(rows, ("rule_success_count", "sample_correct_count"))


def continuation_scheme2(original: list[dict[str, Any]], current: list[dict[str, Any]]) -> list[dict[str, Any]]:
    anchor = {**original[-1], "stage": "original_anchor"}
    threshold = int(anchor["aggregate_token"])
    rows = [anchor] + [
        {**row, "stage": "continuation"}
        for row in current if int(row["aggregate_token"]) > threshold
    ]
    return compact(rows, ("aggregate_token", "rule_success_count", "sample_correct_count"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original-auto", type=Path, default=DEFAULT_ORIGINAL)
    parser.add_argument("--current-auto", type=Path, default=DEFAULT_CURRENT)
    parser.add_argument("--ours", type=Path, default=DEFAULT_OURS)
    parser.add_argument(
        "--ours-continuation-batch",
        type=Path,
        action="append",
        default=[DEFAULT_OURS_CONTINUATION],
    )
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)
    merged_ours_index = args.output_dir / "merged_ours_index.json"
    _, ours_merge_audit = merge_index_continuations(
        args.ours.resolve(),
        [path.resolve() for path in args.ours_continuation_batch],
        "ours_metaop",
        merged_ours_index,
    )
    original_raw, _ = load_auto(args.original_auto.resolve())
    current_raw, _ = load_auto(args.current_auto.resolve())
    original_ours_raw, _ = load_ours(args.ours.resolve())
    current_ours_raw, _ = load_ours(merged_ours_index.resolve())
    original, original_audit = fill_collection(original_raw)
    current, current_audit = fill_collection(current_raw)
    original_ours, original_ours_audit = fill_collection(original_ours_raw)
    current_ours, current_ours_audit = fill_collection(current_ours_raw)
    if not (
        set(original) == set(current) == set(original_ours) == set(current_ours)
        and len(current) == 29
    ):
        raise ValueError("Inputs do not contain the same 29 Python rules")

    original_curve = full_curve(original)
    current_curve = full_curve(current)
    original_ours_curve = full_curve(original_ours)
    current_ours_curve = full_curve(current_ours)
    old_s1 = scheme1(original_curve, original)
    current_s1 = scheme1(current_curve, current)
    old_ours_s1 = scheme1(original_ours_curve, original_ours)
    current_ours_s1 = scheme1(current_ours_curve, current_ours)
    data1 = {
        "ours_original": old_ours_s1,
        "ours_continuation": continuation_scheme1(current_ours_s1, original_ours),
        "auto_original": old_s1,
        "auto_continuation": continuation_scheme1(current_s1, original),
    }

    old_s2 = scheme2_data({"value": original_curve})["value"]
    current_s2 = scheme2_data({"value": current_curve})["value"]
    old_ours_s2 = scheme2_data({"value": original_ours_curve})["value"]
    current_ours_s2 = scheme2_data({"value": current_ours_curve})["value"]
    data2 = {
        "ours_original": old_ours_s2,
        "ours_continuation": continuation_scheme2(old_ours_s2, current_ours_s2),
        "auto_original": old_s2,
        "auto_continuation": continuation_scheme2(old_s2, current_s2),
    }

    stub = {"rule_count": 29, "sample_count": 222}
    old_s3 = scheme3_data(stub, {"value": original_curve})["value"]
    current_s3 = scheme3_data(stub, {"value": current_curve})["value"]
    old_ours_s3 = scheme3_data(stub, {"value": original_ours_curve})["value"]
    current_ours_s3 = scheme3_data(stub, {"value": current_ours_curve})["value"]
    old_rank = int(old_s3["rule_marginal"][-1]["success_count"])
    rule_continuation = [{**old_s3["rule_marginal"][-1], "connector": True}] + [
        {**row, "stage": "continuation"}
        for row in current_s3["rule_marginal"] if int(row["success_count"]) > old_rank
    ]
    new_sample = [
        row for row in current_s3["sample_marginal"]
        if int(row["aggregate_token"]) > int(original_audit["filled_total"])
    ]
    sample_continuation = []
    if old_s3["sample_marginal"] and new_sample:
        sample_continuation.append({**old_s3["sample_marginal"][-1], "connector": True})
    sample_continuation += [{**row, "stage": "continuation"} for row in new_sample]
    continuation_s3 = {
        "rule_marginal": rule_continuation,
        "sample_marginal": sample_continuation,
        "trailing_token_without_new_rule": current_s3["trailing_token_without_new_rule"],
        "final_aggregate_token": current_s3["final_aggregate_token"],
        "final_aggregate_token_exact": False,
    }
    old_ours_rank = int(old_ours_s3["rule_marginal"][-1]["success_count"])
    ours_rule_rows = [
        {**row, "stage": "continuation"}
        for row in current_ours_s3["rule_marginal"]
        if int(row["success_count"]) > old_ours_rank
    ]
    ours_rule_continuation = []
    if ours_rule_rows:
        ours_rule_continuation.append({**old_ours_s3["rule_marginal"][-1], "connector": True})
        ours_rule_continuation.extend(ours_rule_rows)
    new_ours_sample = [
        row for row in current_ours_s3["sample_marginal"]
        if int(row["aggregate_token"]) > int(original_ours_audit["filled_total"])
    ]
    ours_sample_continuation = []
    if old_ours_s3["sample_marginal"] and new_ours_sample:
        ours_sample_continuation.append({**old_ours_s3["sample_marginal"][-1], "connector": True})
    ours_sample_continuation.extend(
        {**row, "stage": "continuation"} for row in new_ours_sample
    )
    ours_continuation_s3 = {
        "rule_marginal": ours_rule_continuation,
        "sample_marginal": ours_sample_continuation,
        "trailing_token_without_new_rule": current_ours_s3["trailing_token_without_new_rule"],
        "final_aggregate_token": current_ours_s3["final_aggregate_token"],
        "final_aggregate_token_exact": current_ours_s3["final_aggregate_token_exact"],
    }
    data3 = {
        "ours_original": old_ours_s3,
        "ours_continuation": ours_continuation_s3,
        "auto_original": old_s3,
        "auto_continuation": continuation_s3,
    }

    newly_successful = sorted(
        task_id for task_id in current
        if any(row["success"] for row in current[task_id]["candidates"])
        and not any(row["success"] for row in original[task_id]["candidates"])
    )
    audit = {
        "token_fill_policy": "Missing per-call Token uses the preceding known per-call Token; consecutive missing calls carry forward the same value.",
        "ours_merge": ours_merge_audit,
        "ours_original": original_ours_audit,
        "ours_current": current_ours_audit,
        "auto_original": original_audit,
        "auto_current": current_audit,
        "newly_successful_rules": newly_successful,
        "ours_newly_successful_rules": sorted(
            task_id for task_id in current_ours
            if any(row["success"] for row in current_ours[task_id]["candidates"])
            and not any(row["success"] for row in original_ours[task_id]["candidates"])
        ),
        "endpoints": {
            "ours_original": original_ours_curve[-1],
            "ours_current": current_ours_curve[-1],
            "auto_original": original_curve[-1],
            "auto_current": current_curve[-1],
        },
    }
    sources = {
        "ours_original": str(args.ours.resolve()),
        "ours_current": str(merged_ours_index.resolve()),
        "ours_continuation_batches": [str(path.resolve()) for path in args.ours_continuation_batch],
        "auto_original": str(args.original_auto.resolve()),
        "auto_current": str(args.current_auto.resolve()),
    }
    dataset = {
        "language": "Python",
        "rule_count": 29,
        "sample_count": 222,
        "labels": {
            "ours_original": "Ours 原结果",
            "ours_continuation": "Ours 新增15轮",
            "auto_original": "AutoChecker 原始15轮",
            "auto_continuation": "AutoChecker 续跑新增",
        },
        "plot_order": ["ours_original", "ours_continuation", "auto_original", "auto_continuation"],
        "colors": {
            "ours_original": "#16865c",
            "ours_continuation": "#8b5cf6",
            "auto_original": "#d66722",
            "auto_continuation": "#2563eb",
        },
        "inexact_source_points": [],
        "footnote": f"缺失调用按上一条已知调用Token填补：{current_audit['missing_calls']}次，共{current_audit['imputed_tokens']:,} Token；曲线只到实际数据端点。",
        "scheme3_footnote": "紫/蓝色连接各自原始端点与续跑真实节点；无新增成功规则则不增加规则级节点；样本边际成本保留负值。",
    }

    for number, data in ((1, data1), (2, data2), (3, data3)):
        payload = {
            "schema_version": 1,
            "scheme": number,
            "sources": sources,
            "audit": audit,
            "data": data,
        }
        (args.output_dir / f"scheme{number}.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        if number in (1, 2):
            draw_scheme12(args.output_dir / f"scheme{number}.png", dataset, data, number)
        else:
            draw_scheme3(args.output_dir / "scheme3.png", dataset, data)
    manifest = {"sources": sources, "audit": audit, "files": [f"scheme{i}.{ext}" for i in (1, 2, 3) for ext in ("json", "png")]}
    (args.output_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(args.output_dir.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
