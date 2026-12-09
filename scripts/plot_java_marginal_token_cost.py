#!/usr/bin/env python3
"""Plot Java rule-level marginal and cumulative first-success token costs."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SUMMARY = REPO_ROOT / "output/token/java-latest/summary.json"
DEFAULT_OUTPUT = REPO_ROOT / "output/token/java-latest/report"
METHODS = ("ours_metaop", "qlcoder")
LABELS = {"ours_metaop": "Ours MetaOp", "qlcoder": "QLCoder"}
COLORS = {"ours_metaop": "#16865c", "qlcoder": "#d66722"}


def read_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def font_path(bold: bool = False) -> Path:
    fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    names = ["msyhbd.ttc", "arialbd.ttf"] if bold else ["msyh.ttc", "arial.ttf"]
    for name in names:
        candidate = fonts / name
        if candidate.exists():
            return candidate
    raise FileNotFoundError("No suitable Windows font found")


def build_metrics(summary: dict[str, Any]) -> dict[str, Any]:
    tasks = summary["tasks"]
    methods: dict[str, Any] = {}
    for method in METHODS:
        selected = [task for task in tasks if task["method"] == method]
        successful = sorted(
            (task for task in selected if task["status"] == "success"),
            key=lambda task: (int(task["first_success_tokens"]), task["task_id"]),
        )
        failed = [task for task in selected if task["status"] != "success"]
        cumulative = 0
        points = []
        for rank, task in enumerate(successful, start=1):
            first_tokens = int(task["first_success_tokens"])
            cumulative += first_tokens
            points.append({
                "rank": rank,
                "task_id": task["task_id"],
                "first_success_tokens": first_tokens,
                "cumulative_first_success_tokens": cumulative,
            })
        all_total = sum(int(task["total_tokens"]) for task in selected)
        failure_total = sum(int(task["total_tokens"]) for task in failed)
        methods[method] = {
            "label": LABELS[method],
            "success_count": len(successful),
            "failed_count": len(failed),
            "success_first_token_total": cumulative,
            "failed_task_token_total": failure_total,
            "all_task_token_total": all_total,
            "all_task_tokens_per_success": all_total / len(successful),
            "failed_tasks": [
                {"task_id": task["task_id"], "total_tokens": int(task["total_tokens"])}
                for task in sorted(failed, key=lambda task: task["task_id"])
            ],
            "points": points,
        }
    return {
        "schema_version": 1,
        "source": str(DEFAULT_SUMMARY),
        "definition": {
            "ordering": "successful rules sorted by first_success_tokens ascending",
            "marginal_cost": "MC(k) = C(k) - C(k-1) = kth sorted rule first_success_tokens",
            "cumulative_cost": "C(k) = sum of the first-success tokens of the first k sorted successful rules",
            "failure_policy": "failed rules are excluded from the success rank but retained in failed_task_token_total and all_task_token_total",
        },
        "common_comparison_ranks": min(methods[m]["success_count"] for m in METHODS),
        "methods": methods,
    }


def draw_png(path: Path, metrics: dict[str, Any]) -> None:
    from PIL import Image, ImageDraw, ImageFont

    width, height = 1800, 1320
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)

    def font(size: int, bold: bool = False):
        return ImageFont.truetype(str(font_path(bold)), size)

    left, right = 165, 75
    plot_width = width - left - right
    panels = [
        (175, 390, "边际 Token 成本", "百万 Token / 新增成功规则", "first_success_tokens"),
        (720, 390, "累计首次成功 Token 成本", "累计百万 Token", "cumulative_first_success_tokens"),
    ]
    max_rank = max(metrics["methods"][method]["success_count"] for method in METHODS)
    common_rank = metrics["common_comparison_ranks"]

    draw.text((70, 42), "Java Ours MetaOp 与 QLCoder：规则级边际 Token 成本", fill="#111827", font=font(36, True))
    draw.text((70, 96), "按每条规则首次成功 Token 从小到大排序；曲线只覆盖真实成功规则。", fill="#4b5563", font=font(21))

    for top, panel_height, title, ylabel, field in panels:
        draw.text((left, top - 50), title, fill="#111827", font=font(26, True))
        max_value = max(
            point[field]
            for method in METHODS
            for point in metrics["methods"][method]["points"]
        )
        max_value *= 1.08
        for tick in range(6):
            ratio = tick / 5
            y = top + panel_height - ratio * panel_height
            draw.line((left, y, width - right, y), fill="#d9dde3", width=2)
            value = max_value * ratio / 1_000_000
            draw.text((50, y - 13), f"{value:.1f}", fill="#4b5563", font=font(18))
        draw.line((left, top, left, top + panel_height), fill="#6b7280", width=2)
        draw.line((left, top + panel_height, width - right, top + panel_height), fill="#6b7280", width=2)
        draw.text((16, top + panel_height // 2 - 15), ylabel, fill="#374151", font=font(18))

        common_x = left + (common_rank - 1) / max(1, max_rank - 1) * plot_width
        draw.line((common_x, top, common_x, top + panel_height), fill="#9ca3af", width=2)
        draw.text((common_x - 82, top + 8), "共同区间终点 k=14", fill="#6b7280", font=font(16))

        for method in METHODS:
            points = []
            for point in metrics["methods"][method]["points"]:
                x = left + (point["rank"] - 1) / max(1, max_rank - 1) * plot_width
                y = top + panel_height - point[field] / max_value * panel_height
                points.append((x, y))
            if len(points) > 1:
                draw.line(points, fill=COLORS[method], width=5, joint="curve")
            for x, y in points:
                draw.ellipse((x - 6, y - 6, x + 6, y + 6), fill=COLORS[method], outline="white", width=2)

        for index, method in enumerate(METHODS):
            x = width - right - 405
            y = top + 25 + index * 40
            draw.line((x, y + 11, x + 55, y + 11), fill=COLORS[method], width=5)
            count = metrics["methods"][method]["success_count"]
            draw.text((x + 70, y), f"{LABELS[method]} ({count}条成功)", fill="#1f2937", font=font(18))

    bottom = panels[-1][0] + panels[-1][1]
    for rank in range(1, max_rank + 1):
        x = left + (rank - 1) / max(1, max_rank - 1) * plot_width
        draw.line((x, bottom, x, bottom + 7), fill="#6b7280", width=1)
        if rank == 1 or rank % 2 == 0 or rank == max_rank:
            draw.text((x - 9, bottom + 14), str(rank), fill="#4b5563", font=font(16))
    draw.text((width // 2 - 155, bottom + 52), "累计成功规则数 k", fill="#374151", font=font(21))

    ours = metrics["methods"]["ours_metaop"]
    ql = metrics["methods"]["qlcoder"]
    footer_y = 1205
    draw.text((70, footer_y), "失败开销（未画入成功排序曲线，但计入实验总成本）：", fill="#111827", font=font(19, True))
    draw.text(
        (70, footer_y + 36),
        f"Ours: {ours['failed_count']}条失败，{ours['failed_task_token_total'] / 1_000_000:.2f}M Token；"
        f"全部任务 {ours['all_task_token_total'] / 1_000_000:.2f}M Token。    "
        f"QLCoder: {ql['failed_count']}条失败，{ql['failed_task_token_total'] / 1_000_000:.2f}M Token；"
        f"全部任务 {ql['all_task_token_total'] / 1_000_000:.2f}M Token。",
        fill="#4b5563",
        font=font(18),
    )
    image.save(path, format="PNG", optimize=True)


def write_markdown(path: Path, metrics: dict[str, Any]) -> None:
    lines = [
        "# Java 规则级边际 Token 成本",
        "",
        "成功规则按首次成功 Token 升序排列。`MC(k)` 等于第 `k` 条规则的首次成功 Token。",
        "失败规则不参与成功排名，但其最终 Token 保留在失败开销和全部任务总成本中。",
        "",
        f"共同可比较区间：`k=1..{metrics['common_comparison_ranks']}`。",
        "",
        "| 方法 | 成功/总数 | 失败任务 Token | 全部任务 Token | 全部任务 Token / 成功规则 |",
        "|---|---:|---:|---:|---:|",
    ]
    for method in METHODS:
        row = metrics["methods"][method]
        lines.append(
            f"| {row['label']} | {row['success_count']}/20 | "
            f"{row['failed_task_token_total']:,} | {row['all_task_token_total']:,} | "
            f"{row['all_task_tokens_per_success']:,.0f} |"
        )
    lines += ["", "## 曲线点", "", "| 方法 | k | CVE | 边际 Token | 累计 Token |", "|---|---:|---|---:|---:|"]
    for method in METHODS:
        for point in metrics["methods"][method]["points"]:
            lines.append(
                f"| {LABELS[method]} | {point['rank']} | {point['task_id']} | "
                f"{point['first_success_tokens']:,} | {point['cumulative_first_success_tokens']:,} |"
            )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    summary = read_json(args.summary)
    metrics = build_metrics(summary)
    metrics["source"] = str(args.summary.resolve())
    json_path = args.output_dir / "java_marginal_token_cost.json"
    md_path = args.output_dir / "java_marginal_token_cost.md"
    png_path = args.output_dir / "java_marginal_token_cost.png"
    json_path.write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_markdown(md_path, metrics)
    draw_png(png_path, metrics)
    print(json_path)
    print(md_path)
    print(png_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
