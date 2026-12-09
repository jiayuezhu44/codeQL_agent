#!/usr/bin/env python3
"""Build reproducible Python token-budget curves for Ours and AutoChecker."""

from __future__ import annotations

import argparse
import json
import os
from bisect import bisect_right
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_AUTO_ROOT = REPO_ROOT / "output/token/first-success-all-20261204-151039-063732/python/autochecker_metaop"
DEFAULT_OURS_INDEX = REPO_ROOT / "output/token/curated-20261206-185441/python-ours_metaop/index.json"
DEFAULT_OUTPUT = REPO_ROOT / "output/token/python-token-budget-curves-20261207"
UPDATED_OURS_TASKS = {"string-concat-in-list", "avoid-sqlalchemy-text"}


def readable_path(path: Path) -> str:
    value = str(path.resolve())
    if os.name == "nt" and not value.startswith("\\\\?\\"):
        return "\\\\?\\" + value
    return value


def read_json(path: Path) -> dict[str, Any]:
    with open(readable_path(path), "r", encoding="utf-8") as handle:
        return json.load(handle)


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    with open(readable_path(path), "r", encoding="utf-8") as handle:
        lines = handle.readlines()
    for line in lines:
        if line.strip():
            rows.append(json.loads(line))
    return rows


def candidate_token(event: dict[str, Any]) -> tuple[int | None, bool]:
    """Return a usable cumulative token coordinate and whether it is exact."""
    exact = event.get("total_tokens")
    if exact is not None:
        return int(exact), bool(event.get("usage_complete", True))
    observed = event.get("observed_total_tokens")
    if observed is not None:
        return int(observed), False
    return None, False


def load_auto(auto_root: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    traces: dict[str, Any] = {}
    inexact: list[dict[str, Any]] = []
    if auto_root.is_file():
        entries = read_json(auto_root)
        result_paths = [Path(item["source"]) for item in entries]
    else:
        result_paths = [task_dir / "result.json" for task_dir in sorted(
            p for p in auto_root.iterdir() if p.is_dir()
        )]
    for result_path in result_paths:
        task_dir = result_path.parent
        events_path = task_dir / "events.jsonl"
        if not result_path.exists() or not events_path.exists():
            continue
        result = read_json(result_path)
        candidates = []
        for event in read_jsonl(events_path):
            if event.get("event") != "candidate":
                continue
            token, token_exact = candidate_token(event)
            matrix = event.get("confusion_matrix")
            if token is None or not matrix:
                continue
            correct = int(matrix.get("TP", 0)) + int(matrix.get("TN", 0))
            samples = sum(int(matrix.get(key, 0)) for key in ("TP", "FP", "FN", "TN"))
            row = {
                "index": int(event.get("candidate_index") or len(candidates) + 1),
                "token": token,
                "token_exact": token_exact,
                "success": bool(event.get("success")),
                "valid": bool(event.get("compilation_successful", True)),
                "correct": correct,
                "samples": samples,
            }
            candidates.append(row)
            if not token_exact:
                inexact.append({"task_id": task_dir.name, **row})
        candidates.sort(key=lambda row: (row["token"], row["index"]))
        task_id = str(result.get("task_id") or task_dir.name)
        traces[task_id] = {
            "task_id": task_id,
            "status": result.get("status"),
            "source": str(result_path),
            "candidates": candidates,
        }
    return traces, inexact


def load_ours(index_path: Path) -> tuple[dict[str, Any], list[dict[str, str]]]:
    traces: dict[str, Any] = {}
    replacements = []
    for item in read_json(index_path):
        task_id = item["task_id"]
        result_path = Path(item["source"])
        task_dir = result_path.parent
        result = read_json(result_path)
        candidates = []
        for event in read_jsonl(task_dir / "events.jsonl"):
            if event.get("event") != "candidate":
                continue
            token, token_exact = candidate_token(event)
            attempt = event.get("attempt")
            if token is None or attempt is None:
                continue
            query_relative = str(event.get("query_path") or "").replace("\\", "/")
            query_relative = query_relative.removeprefix("/results/")
            evaluation_path = task_dir / Path(query_relative).parent / f"evaluation_iter_{int(attempt)}.json"
            if os.path.exists(readable_path(evaluation_path)):
                evaluation = read_json(evaluation_path).get("evaluation")
            else:
                evaluation = None
            valid = bool(event.get("compilation_successful")) and evaluation is not None
            if evaluation:
                correct = int(evaluation.get("tp", 0)) + int(evaluation.get("tn", 0))
                samples = sum(int(evaluation.get(key, 0)) for key in ("tp", "fp", "fn", "tn"))
            else:
                correct = samples = None
            candidates.append({
                "index": int(attempt),
                "token": token,
                "token_exact": token_exact,
                "success": bool(event.get("success")),
                "valid": valid,
                "correct": correct,
                "samples": samples,
            })
        candidates.sort(key=lambda row: (row["token"], row["index"]))
        traces[task_id] = {
            "task_id": task_id,
            "status": result.get("status"),
            "source": str(result_path),
            "candidates": candidates,
        }
        if task_id in UPDATED_OURS_TASKS:
            replacements.append({"task_id": task_id, "source": str(result_path)})
    return traces, replacements


def task_sample_count(trace: dict[str, Any]) -> int:
    counts = [row["samples"] for row in trace["candidates"] if row["valid"] and row["samples"] is not None]
    if not counts:
        raise ValueError(f"No valid evaluation for {trace['task_id']}")
    if len(set(counts)) != 1:
        raise ValueError(f"Sample count changed within {trace['task_id']}: {sorted(set(counts))}")
    return int(counts[0])


def point_at_budget(traces: dict[str, Any], budget: int) -> dict[str, Any]:
    successful = 0
    correct = 0
    samples = 0
    for trace in traces.values():
        eligible = [row for row in trace["candidates"] if row["token"] <= budget]
        if any(row["success"] for row in eligible):
            successful += 1
        samples += task_sample_count(trace)
        valid = [row for row in eligible if row["valid"]]
        if valid:
            correct += int(valid[-1]["correct"])
    rules = len(traces)
    return {
        "budget": budget,
        "rule_success_count": successful,
        "rule_success_rate": successful / rules,
        "sample_correct_count": correct,
        "sample_count": samples,
        "sample_accuracy": correct / samples,
    }


def build_curve(traces: dict[str, Any], budgets: list[int]) -> list[dict[str, Any]]:
    return [point_at_budget(traces, budget) for budget in budgets]


def compact_curve(curve: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep only points where at least one plotted metric changes."""
    compact = []
    last = None
    for point in curve:
        state = (point["rule_success_count"], point["sample_correct_count"])
        if state != last or point is curve[-1]:
            compact.append(point)
            last = state
    return compact


def endpoint(curve: list[dict[str, Any]]) -> dict[str, Any]:
    return curve[-1]


def selected_rows(method_curves: dict[str, list[dict[str, Any]]], budgets: list[int]) -> list[dict[str, Any]]:
    rows = []
    for budget in budgets:
        row: dict[str, Any] = {"budget": budget}
        for method, curve in method_curves.items():
            coords = [point["budget"] for point in curve]
            if budget > coords[-1]:
                row[method] = None
            else:
                idx = max(0, bisect_right(coords, budget) - 1)
                row[method] = curve[idx]
        rows.append(row)
    return rows


def write_markdown(path: Path, payload: dict[str, Any]) -> None:
    ours = payload["endpoints"]["ours"]
    auto = payload["endpoints"]["autochecker_original"]
    lines = [
        "# Python Token Budget Curves",
        "",
        "## Data selection",
        "",
        "- AutoChecker: original 15-round batch, without the later eight-rule rerun.",
        "- Ours: original batch with `string-concat-in-list` and `avoid-sqlalchemy-text` replaced by their updated runs.",
        "- Evaluation set: 29 rules and 222 labeled samples.",
        "",
        "## Definitions",
        "",
        "- X-axis: cumulative model tokens available to one rule.",
        "- Rule curve: proportion of rules whose first complete success used no more than the token budget.",
        "- Sample curve: micro accuracy of the latest valid checker available for every rule at the token budget.",
        "- A compile-failed candidate consumes tokens but does not replace the previous valid checker.",
        "",
        "## Endpoint audit",
        "",
        "| Method | Rules | Samples | Max observed token budget |",
        "|---|---:|---:|---:|",
        f"| Ours | {ours['rule_success_count']}/29 ({ours['rule_success_rate']:.1%}) | {ours['sample_correct_count']}/222 ({ours['sample_accuracy']:.1%}) | {payload['audit']['max_observed_token_budget']['ours']:,} |",
        f"| Original AutoChecker | {auto['rule_success_count']}/29 ({auto['rule_success_rate']:.1%}) | {auto['sample_correct_count']}/222 ({auto['sample_accuracy']:.1%}) | {payload['audit']['max_observed_token_budget']['autochecker_original']:,} |",
        "",
        "## Selected token budgets",
        "",
        "| Budget | Ours rules | Ours samples | Auto rules | Auto samples |",
        "|---:|---:|---:|---:|---:|",
    ]
    for row in payload["selected_budgets"]:
        ours_row = row["ours"]
        auto_row = row["autochecker_original"]
        auto_rules = "N/A" if auto_row is None else f"{auto_row['rule_success_count']}/29 ({auto_row['rule_success_rate']:.1%})"
        auto_samples = "N/A" if auto_row is None else f"{auto_row['sample_correct_count']}/222 ({auto_row['sample_accuracy']:.1%})"
        lines.append(
            f"| {row['budget']:,} | {ours_row['rule_success_count']}/29 ({ours_row['rule_success_rate']:.1%}) "
            f"| {ours_row['sample_correct_count']}/222 ({ours_row['sample_accuracy']:.1%}) "
            f"| {auto_rules} | {auto_samples} |"
        )
    lines.extend([
        "",
        "## Token completeness",
        "",
        f"AutoChecker contains {len(payload['audit']['autochecker_inexact_token_candidates'])} candidate checkpoints whose cumulative tokens are observed lower bounds after a network error. "
        "They are retained so the endpoint matches the original experiment table; each is marked `token_exact: false` in JSON.",
        "",
        "The sample curve is reconstructable from TP/FP/FN/TN and does not identify which individual sample became correct. "
        "A per-sample first-success-token curve would require sample IDs and a rerun or reevaluation of AutoChecker candidates.",
    ])
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def plot_curves(path: Path, curves: dict[str, list[dict[str, Any]]], inexact_count: int) -> None:
    from PIL import Image, ImageDraw, ImageFont

    width, height = 1800, 1300
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    font_dir = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"

    def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
        name = "arialbd.ttf" if bold else "arial.ttf"
        return ImageFont.truetype(str(font_dir / name), size)

    colors = {"ours": "#16865c", "autochecker_original": "#d66722"}
    labels = {"ours": "Ours (original + 2 updated rules)", "autochecker_original": "AutoChecker (original)"}
    left, right = 155, 70
    plot_width = width - left - right
    panels = [(170, 430, "Rule-level first-success coverage", "Rules completed", "rule_success_rate"),
              (695, 430, "Sample-level micro accuracy of latest valid checker", "Correct samples", "sample_accuracy")]
    max_budget = max(point["budget"] for curve in curves.values() for point in curve)

    draw.text((70, 42), "Python CodeQL Agent Token Efficiency", fill="#111827", font=font(36, True))
    for top, panel_height, title, ylabel, metric in panels:
        draw.text((left, top - 58), title, fill="#111827", font=font(25, True))
        for tick in range(0, 6):
            rate = tick / 5
            y = top + panel_height - rate * panel_height
            draw.line((left, y, width - right, y), fill="#d9dde3", width=2)
            draw.text((70, y - 13), f"{rate:.0%}", fill="#4b5563", font=font(19))
        draw.line((left, top, left, top + panel_height), fill="#6b7280", width=2)
        draw.line((left, top + panel_height, width - right, top + panel_height), fill="#6b7280", width=2)
        draw.text((15, top + panel_height // 2 - 12), ylabel, fill="#374151", font=font(18))
        for method in ("ours", "autochecker_original"):
            points = []
            previous_y = None
            for point in curves[method]:
                x = left + point["budget"] / max_budget * plot_width
                y = top + panel_height - point[metric] * panel_height
                if previous_y is not None:
                    points.append((x, previous_y))
                points.append((x, y))
                previous_y = y
            draw.line(points, fill=colors[method], width=6, joint="curve")
            end_x, end_y = points[-1]
            draw.ellipse((end_x - 7, end_y - 7, end_x + 7, end_y + 7), fill=colors[method])
        legend_y = top + 25
        for index, method in enumerate(("ours", "autochecker_original")):
            legend_x = width - right - 510
            y = legend_y + index * 38
            draw.line((legend_x, y + 11, legend_x + 55, y + 11), fill=colors[method], width=6)
            draw.text((legend_x + 70, y), labels[method], fill="#1f2937", font=font(18))

    bottom = panels[-1][0] + panels[-1][1]
    for tick in range(0, 6):
        budget = max_budget * tick / 5
        x = left + tick / 5 * plot_width
        draw.line((x, bottom, x, bottom + 9), fill="#6b7280", width=2)
        draw.text((x - 28, bottom + 17), f"{budget / 1_000_000:.1f}", fill="#4b5563", font=font(18))
    draw.text((width // 2 - 230, bottom + 58), "Per-rule cumulative model-token budget (millions)", fill="#374151", font=font(20))
    footnote = (f"29 rules / 222 samples. Each line ends at its last observed candidate token. {inexact_count} AutoChecker checkpoints "
                "use observed token lower bounds after a network error.")
    draw.text((70, height - 45), footnote, fill="#4b5563", font=font(16))
    image.save(path, format="PNG", optimize=True)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--auto-root", type=Path, default=DEFAULT_AUTO_ROOT)
    parser.add_argument("--ours-index", type=Path, default=DEFAULT_OURS_INDEX)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    auto, inexact = load_auto(args.auto_root.resolve())
    ours, replacements = load_ours(args.ours_index.resolve())
    if set(auto) != set(ours):
        raise ValueError(f"Task sets differ: auto-only={sorted(set(auto) - set(ours))}, ours-only={sorted(set(ours) - set(auto))}")
    if len(auto) != 29:
        raise ValueError(f"Expected 29 rules, found {len(auto)}")
    if {item["task_id"] for item in replacements} != UPDATED_OURS_TASKS:
        raise ValueError(f"Updated Ours sources differ from requested two rules: {replacements}")

    budgets_by_method = {}
    for method, traces in (("ours", ours), ("autochecker_original", auto)):
        budgets = {0}
        for trace in traces.values():
            budgets.update(row["token"] for row in trace["candidates"])
        budgets_by_method[method] = sorted(budgets)
    full_curves = {
        "ours": build_curve(ours, budgets_by_method["ours"]),
        "autochecker_original": build_curve(auto, budgets_by_method["autochecker_original"]),
    }
    endpoints = {method: endpoint(curve) for method, curve in full_curves.items()}
    expected = {
        "ours": (27, 219),
        "autochecker_original": (25, 214),
    }
    for method, (rules, samples) in expected.items():
        actual = endpoints[method]
        if (actual["rule_success_count"], actual["sample_correct_count"]) != (rules, samples):
            raise ValueError(
                f"{method} endpoint does not match the approved table: "
                f"got {actual['rule_success_count']} rules and {actual['sample_correct_count']} samples"
            )

    args.output_dir.mkdir(parents=True, exist_ok=True)
    overall_max = max(values[-1] for values in budgets_by_method.values())
    selected = [250_000, 500_000, 1_000_000, 2_000_000, 4_000_000, 6_000_000, overall_max]
    selected = sorted(set(value for value in selected if value <= overall_max))
    payload = {
        "schema_version": 1,
        "definition": {
            "x_axis": "per-rule cumulative model-token budget",
            "rule_y": "first-complete-success rule proportion",
            "sample_y": "micro accuracy of each rule's latest valid checker at the budget",
        },
        "sources": {
            "autochecker_original_root": str(args.auto_root.resolve()),
            "ours_curated_index": str(args.ours_index.resolve()),
            "ours_updated_rules": replacements,
        },
        "audit": {
            "rules": 29,
            "samples": 222,
            "max_observed_token_budget": {
                "ours": max(row["token"] for trace in ours.values() for row in trace["candidates"]),
                "autochecker_original": max(row["token"] for trace in auto.values() for row in trace["candidates"]),
            },
            "autochecker_inexact_token_candidates": inexact,
            "note": "Inexact AutoChecker checkpoints use observed cumulative-token lower bounds.",
        },
        "endpoints": endpoints,
        "selected_budgets": selected_rows(full_curves, selected),
        "curves": {method: compact_curve(curve) for method, curve in full_curves.items()},
        "task_traces": {"ours": ours, "autochecker_original": auto},
    }
    json_path = args.output_dir / "scheme1_token_budget_curves.json"
    md_path = args.output_dir / "scheme1_token_budget_curves.md"
    png_path = args.output_dir / "scheme1_token_budget_curves.png"
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_markdown(md_path, payload)
    plot_curves(png_path, full_curves, len(inexact))
    print(f"JSON: {json_path}")
    print(f"Markdown: {md_path}")
    print(f"PNG: {png_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
