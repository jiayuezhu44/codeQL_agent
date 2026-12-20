#!/usr/bin/env python3
"""Overlay original, alignment, and all-samples-success Python results."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from generate_python_autochecker_continuation_overlay import (
    continuation_scheme1,
    continuation_scheme2,
    fill_collection,
    full_curve,
    scheme1,
)
from generate_token_efficiency_schemes import draw_scheme12, draw_scheme3, scheme2_data, scheme3_data
from plot_python_token_budget_curves import load_auto, load_ours
from report_python_autochecker_continuation import merge_index_continuations


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_AUTO_ORIGINAL = ROOT / "output/token/first-success-all-20261204-151039-063732/python/autochecker_metaop"
DEFAULT_AUTO_ALIGNMENT = ROOT / "output/token/autochecker-failed3-next15-90-20261211/report/merged_autochecker_index.json"
DEFAULT_AUTO_FINAL_BATCH = ROOT / "output/token/python-auto-until-all-20261212-phase0002-r120"
DEFAULT_OURS_ORIGINAL = ROOT / "output/token/curated-20261206-185441/python-ours_metaop/index.json"
DEFAULT_OURS_ALIGNMENT_BATCH = ROOT / "output/token/ours-failed2-plus15-20261210"
DEFAULT_OURS_REGEX_FINAL_BATCH = ROOT / "output/token/python-ours-until-all-20261212-phase0002-r60"
DEFAULT_OURS_HARDCODED_FINAL_BATCH = ROOT / "output/token/hc-all-1213-phase0002-r60"
DEFAULT_OUTPUT = ROOT / "output/token/python-autochecker-final-overlay-20261214"


def scheme3_segment(previous: dict[str, Any], current: dict[str, Any], previous_total: int, stage: str) -> dict[str, Any]:
    previous_rank = int(previous["rule_marginal"][-1]["success_count"])
    rule_rows = [{**row, "stage": stage} for row in current["rule_marginal"] if int(row["success_count"]) > previous_rank]
    rule_segment: list[dict[str, Any]] = []
    if rule_rows:
        rule_segment.append({**previous["rule_marginal"][-1], "connector": True})
        rule_segment.extend(rule_rows)
    sample_rows = [{**row, "stage": stage} for row in current["sample_marginal"] if int(row["aggregate_token"]) > previous_total]
    sample_segment: list[dict[str, Any]] = []
    if sample_rows and previous["sample_marginal"]:
        sample_segment.append({**previous["sample_marginal"][-1], "connector": True})
    sample_segment.extend(sample_rows)
    return {
        "rule_marginal": rule_segment,
        "sample_marginal": sample_segment,
        "trailing_token_without_new_rule": current["trailing_token_without_new_rule"],
        "final_aggregate_token": current["final_aggregate_token"],
        "final_aggregate_token_exact": current["final_aggregate_token_exact"],
    }


def endpoint(curve: list[dict[str, Any]]) -> dict[str, Any]:
    row = curve[-1]
    return {
        "aggregate_token": int(row["aggregate_token"]),
        "aggregate_token_exact": bool(row["aggregate_token_exact"]),
        "rule_success_count": int(row["rule_success_count"]),
        "rule_success_rate": row["rule_success_rate"],
        "sample_correct_count": int(row["sample_correct_count"]),
        "sample_accuracy": row["sample_accuracy"],
    }


def prefix_through_state(curve: list[dict[str, Any]], rules: int, samples: int) -> list[dict[str, Any]]:
    """Return the real curve prefix ending at the first exact target state."""
    for index, row in enumerate(curve):
        if int(row["rule_success_count"]) == rules and int(row["sample_correct_count"]) == samples:
            return curve[: index + 1]
    raise ValueError(f"No checkpoint reaches exactly {rules} rules and {samples} samples")


def continuation_after(previous: list[dict[str, Any]], current: list[dict[str, Any]], x_key: str) -> list[dict[str, Any]]:
    anchor = {**previous[-1], "stage": "previous_anchor"}
    threshold = int(anchor[x_key])
    return [anchor] + [{**row, "stage": "continuation"} for row in current if int(row[x_key]) > threshold]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--auto-original", type=Path, default=DEFAULT_AUTO_ORIGINAL)
    parser.add_argument("--auto-alignment", type=Path, default=DEFAULT_AUTO_ALIGNMENT)
    parser.add_argument("--auto-final-batch", type=Path, default=DEFAULT_AUTO_FINAL_BATCH)
    parser.add_argument("--ours-original", type=Path, default=DEFAULT_OURS_ORIGINAL)
    parser.add_argument("--ours-alignment-batch", type=Path, default=DEFAULT_OURS_ALIGNMENT_BATCH)
    parser.add_argument("--ours-regex-final-batch", type=Path, default=DEFAULT_OURS_REGEX_FINAL_BATCH)
    parser.add_argument("--ours-hardcoded-final-batch", type=Path, default=DEFAULT_OURS_HARDCODED_FINAL_BATCH)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)

    ours_alignment_index = output / "merged_ours_alignment_index.json"
    _, ours_alignment_merge = merge_index_continuations(
        args.ours_original.resolve(), [args.ours_alignment_batch.resolve()],
        "ours_metaop", ours_alignment_index,
    )
    ours_final_index = output / "merged_ours_final_index.json"
    _, ours_final_merge = merge_index_continuations(
        ours_alignment_index,
        [args.ours_regex_final_batch.resolve(), args.ours_hardcoded_final_batch.resolve()],
        "ours_metaop", ours_final_index,
    )
    auto_final_index = output / "merged_autochecker_final_index.json"
    _, auto_final_merge = merge_index_continuations(
        args.auto_alignment.resolve(), [args.auto_final_batch.resolve()],
        "autochecker_metaop", auto_final_index,
    )

    raw = {
        "ours_original": load_ours(args.ours_original.resolve())[0],
        "ours_alignment": load_ours(ours_alignment_index)[0],
        "ours_final": load_ours(ours_final_index)[0],
        "auto_original": load_auto(args.auto_original.resolve())[0],
        "auto_alignment": load_auto(args.auto_alignment.resolve())[0],
        "auto_final": load_auto(auto_final_index)[0],
    }
    traces, token_audits = {}, {}
    for name, collection in raw.items():
        traces[name], token_audits[name] = fill_collection(collection)
    if any(len(collection) != 29 for collection in traces.values()):
        raise ValueError("Every stage must contain exactly 29 Python rules")

    curves = {name: full_curve(collection) for name, collection in traces.items()}
    auto_match_curve = prefix_through_state(curves["auto_alignment"], 27, 220)
    stage_curves = {**curves, "auto_alignment": auto_match_curve}
    s1 = {name: scheme1(curve, traces[name]) for name, curve in stage_curves.items()}
    data1 = {
        "ours_original": s1["ours_original"],
        "ours_alignment": continuation_scheme1(s1["ours_alignment"], traces["ours_original"]),
        "ours_final": continuation_after(s1["ours_alignment"], s1["ours_final"], "budget"),
        "auto_original": s1["auto_original"],
        "auto_alignment": continuation_scheme1(s1["auto_alignment"], traces["auto_original"]),
        "auto_final": continuation_after(s1["auto_alignment"], s1["auto_final"], "budget"),
    }
    s2 = {name: scheme2_data({"value": curve})["value"] for name, curve in stage_curves.items()}
    data2 = {
        "ours_original": s2["ours_original"],
        "ours_alignment": continuation_scheme2(s2["ours_original"], s2["ours_alignment"]),
        "ours_final": continuation_scheme2(s2["ours_alignment"], s2["ours_final"]),
        "auto_original": s2["auto_original"],
        "auto_alignment": continuation_scheme2(s2["auto_original"], s2["auto_alignment"]),
        "auto_final": continuation_scheme2(s2["auto_alignment"], s2["auto_final"]),
    }

    stub = {"rule_count": 29, "sample_count": 222}
    s3 = {name: scheme3_data(stub, {"value": curve})["value"] for name, curve in stage_curves.items()}
    data3 = {
        "ours_original": s3["ours_original"],
        "ours_alignment": scheme3_segment(
            s3["ours_original"], s3["ours_alignment"],
            token_audits["ours_original"]["filled_total"], "alignment",
        ),
        "ours_final": scheme3_segment(
            s3["ours_alignment"], s3["ours_final"],
            token_audits["ours_alignment"]["filled_total"], "final",
        ),
        "auto_original": s3["auto_original"],
        "auto_alignment": scheme3_segment(
            s3["auto_original"], s3["auto_alignment"],
            token_audits["auto_original"]["filled_total"], "alignment",
        ),
        "auto_final": scheme3_segment(
            s3["auto_alignment"], s3["auto_final"],
            int(auto_match_curve[-1]["aggregate_token"]), "final",
        ),
    }

    endpoints = {name: endpoint(curve) for name, curve in stage_curves.items()}
    audit = {
        "token_fill_policy": "Missing per-call Token uses the immediately preceding known per-call Token.",
        "stage_definition": {
            "alignment": {
                "meaning": "Both methods have exactly 27/29 successful rules and 220/222 correct samples.",
                "ours": endpoints["ours_alignment"],
                "autochecker": endpoints["auto_alignment"],
            },
            "final": {
                "meaning": "Both methods have reached all 29 rules and all 222 samples.",
                "ours": endpoints["ours_final"],
                "autochecker": endpoints["auto_final"],
            },
        },
        "token_audits": token_audits,
        "merge_audits": {
            "ours_alignment": ours_alignment_merge,
            "ours_final": ours_final_merge,
            "auto_final": auto_final_merge,
        },
        "endpoints": endpoints,
    }
    sources = {
        "ours_original": str(args.ours_original.resolve()),
        "ours_alignment": str(ours_alignment_index),
        "ours_final": str(ours_final_index),
        "auto_original": str(args.auto_original.resolve()),
        "auto_alignment": str(args.auto_alignment.resolve()),
        "auto_final": str(auto_final_index),
        "ours_final_batches": [
            str(args.ours_regex_final_batch.resolve()),
            str(args.ours_hardcoded_final_batch.resolve()),
        ],
        "auto_final_batch": str(args.auto_final_batch.resolve()),
    }
    dataset = {
        "language": "Python",
        "rule_count": 29,
        "sample_count": 222,
        "labels": {
            "ours_original": "Ours 原始结果",
            "ours_alignment": "Ours 对齐阶段 220/222",
            "ours_final": "Ours 最终 222/222",
            "auto_original": "AutoChecker 原始结果",
            "auto_alignment": "AutoChecker 对齐阶段 220/222",
            "auto_final": "AutoChecker 最终 222/222",
        },
        "plot_order": [
            "ours_original", "ours_alignment", "ours_final",
            "auto_original", "auto_alignment", "auto_final",
        ],
        "colors": {
            "ours_original": "#16865c",
            "ours_alignment": "#7c3aed",
            "ours_final": "#0891b2",
            "auto_original": "#d66722",
            "auto_alignment": "#2563eb",
            "auto_final": "#dc2626",
        },
        "inexact_source_points": [],
        "footnote": (
            "仅连接真实候选/Token事件；对齐阶段两者均为27/29条规则、220/222个样本；"
            f"最终均为29/29与222/222。AutoChecker缺失调用沿用上一调用Token，共填补{token_audits['auto_final']['missing_calls']}次。"
        ),
        "scheme3_footnote": (
            "边际值由真实阶段数据计算；负值保留在零轴下方；仅连接有效节点。"
            "紫/蓝表示对齐阶段，青/红表示最终全通过阶段。"
        ),
    }
    for number, data in ((1, data1), (2, data2), (3, data3)):
        payload = {
            "schema_version": 2,
            "scheme": number,
            "sources": sources,
            "audit": audit,
            "data": data,
        }
        (output / f"scheme{number}.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        if number in (1, 2):
            draw_scheme12(output / f"scheme{number}.png", dataset, data, number)
        else:
            draw_scheme3(output / "scheme3.png", dataset, data)

    manifest = {
        "schema_version": 2,
        "generated_at": "2026-12-14",
        "sources": sources,
        "audit": audit,
        "files": [f"scheme{i}.{ext}" for i in (1, 2, 3) for ext in ("json", "png")],
    }
    (output / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
