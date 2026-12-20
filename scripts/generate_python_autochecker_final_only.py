#!/usr/bin/env python3
"""Draw final merged Python Ours vs AutoChecker curves, one line per method."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from generate_python_autochecker_continuation_overlay import fill_collection, full_curve, scheme1
from generate_token_efficiency_schemes import (
    draw_scheme12,
    draw_scheme3,
    font_path,
    scheme2_data,
    scheme3_data,
)
from plot_python_token_budget_curves import load_auto, load_ours


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MERGED = ROOT / "output/token/python-autochecker-final-overlay-20261214"
DEFAULT_OUTPUT = ROOT / "output/token/python-autochecker-final-only-20261215"

COLORS = {"ours": "#16865c", "autochecker": "#d66722"}
LABELS = {"ours": "Ours", "autochecker": "AutoChecker"}


def endpoint(curve: list[dict[str, Any]]) -> dict[str, Any]:
    row = curve[-1]
    return {
        "budget": int(row["budget"]),
        "aggregate_token": int(row["aggregate_token"]),
        "aggregate_token_exact": bool(row["aggregate_token_exact"]),
        "rule_success_count": int(row["rule_success_count"]),
        "rule_success_rate": float(row["rule_success_rate"]),
        "sample_correct_count": int(row["sample_correct_count"]),
        "sample_accuracy": float(row["sample_accuracy"]),
    }


def metric_box(path: Path, scheme: int, endpoints: dict[str, dict[str, Any]], data3: dict[str, Any] | None = None) -> None:
    image = Image.open(path).convert("RGB")
    draw = ImageDraw.Draw(image)
    regular = ImageFont.truetype(str(font_path(False)), 18)
    bold = ImageFont.truetype(str(font_path(True)), 19)
    x0, y0, x1, y1 = 890, 24, 1725, 157
    draw.rounded_rectangle((x0, y0, x1, y1), radius=14, fill="#f8fafc", outline="#cbd5e1", width=2)
    draw.text((x0 + 20, y0 + 12), "最终全通过关键数字", fill="#111827", font=bold)
    for index, method in enumerate(("ours", "autochecker")):
        y = y0 + 48 + index * 38
        draw.line((x0 + 22, y + 10, x0 + 65, y + 10), fill=COLORS[method], width=5)
        end = endpoints[method]
        if scheme == 1:
            text = (
                f"{LABELS[method]}：29/29规则，222/222样本；"
                f"单规则预算 {end['budget'] / 1_000_000:.2f}M"
            )
        elif scheme == 2:
            text = (
                f"{LABELS[method]}：29/29规则，222/222样本；"
                f"累计 Token {end['aggregate_token'] / 1_000_000:.2f}M"
            )
        else:
            rule_last = data3[method]["rule_marginal"][-1]["marginal_token_per_rule"]
            sample_values = [
                row["marginal_token_per_sample"] for row in data3[method]["sample_marginal"]
                if row["marginal_token_per_sample"] is not None
            ]
            sample_last = sample_values[-1]
            text = (
                f"{LABELS[method]}：总Token {end['aggregate_token'] / 1_000_000:.2f}M；"
                f"末规则 {rule_last / 1_000_000:.2f}M/条；末窗口 {sample_last / 1_000_000:.2f}M/样本"
            )
        draw.text((x0 + 80, y), text, fill="#1f2937", font=regular)
    image.save(path, format="PNG", optimize=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--ours-index", type=Path,
        default=DEFAULT_MERGED / "merged_ours_final_index.json",
    )
    parser.add_argument(
        "--autochecker-index", type=Path,
        default=DEFAULT_MERGED / "merged_autochecker_final_index.json",
    )
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)

    ours_raw = load_ours(args.ours_index.resolve())[0]
    auto_raw = load_auto(args.autochecker_index.resolve())[0]
    ours, ours_audit = fill_collection(ours_raw)
    auto, auto_audit = fill_collection(auto_raw)
    if len(ours) != 29 or len(auto) != 29:
        raise ValueError("Final indexes must each contain exactly 29 rules")

    curves = {"ours": full_curve(ours), "autochecker": full_curve(auto)}
    endpoints = {method: endpoint(curve) for method, curve in curves.items()}
    data1 = {"ours": scheme1(curves["ours"], ours), "autochecker": scheme1(curves["autochecker"], auto)}
    data2 = scheme2_data(curves)
    data3 = scheme3_data({"rule_count": 29, "sample_count": 222}, curves)

    dataset = {
        "language": "Python（最终全通过）",
        "rule_count": 29,
        "sample_count": 222,
        "labels": LABELS,
        "plot_order": ["ours", "autochecker"],
        "colors": COLORS,
        "inexact_source_points": [],
        "footnote": "最终合并数据；每种方法仅一条连续曲线；曲线只连接实际候选/Token节点，均最终达到29/29条规则和222/222个样本。",
        "scheme3_footnote": "最终合并数据；边际值保留正负号；ΔQ=0不绘制；连线仅连接有效实测节点。",
    }
    sources = {
        "ours": str(args.ours_index.resolve()),
        "autochecker": str(args.autochecker_index.resolve()),
    }
    audit = {
        "token_fill_policy": "Missing AutoChecker per-call Token uses the immediately preceding known per-call Token.",
        "one_line_per_method": True,
        "endpoints": endpoints,
        "token_audits": {"ours": ours_audit, "autochecker": auto_audit},
    }

    for number, data in ((1, data1), (2, data2), (3, data3)):
        payload = {
            "schema_version": 1,
            "scheme": number,
            "sources": sources,
            "audit": audit,
            "data": data,
        }
        (output / f"scheme{number}.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        image_path = output / f"scheme{number}.png"
        if number in (1, 2):
            draw_scheme12(image_path, dataset, data, number)
            metric_box(image_path, number, endpoints)
        else:
            draw_scheme3(image_path, dataset, data)
            metric_box(image_path, number, endpoints, data3)

    manifest = {
        "schema_version": 1,
        "generated_at": "2026-12-15",
        "description": "Final all-success curves, one continuous line per method.",
        "sources": sources,
        "audit": audit,
        "files": [f"scheme{i}.{ext}" for i in (1, 2, 3) for ext in ("png", "json")],
    }
    (output / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
