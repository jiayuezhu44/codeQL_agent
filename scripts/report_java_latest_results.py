#!/usr/bin/env python3
"""Generate the Java comparison table and token-budget coverage curves."""

from __future__ import annotations

import argparse
import csv
import json
import os
import statistics
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SUMMARY = REPO_ROOT / "output/token/java-latest/summary.json"
DEFAULT_OUTPUT = REPO_ROOT / "output/token/java-latest/report"
METHODS = ("ours_metaop", "qlcoder")
METHOD_LABELS = {"ours_metaop": "Ours MetaOp", "qlcoder": "QLCoder"}
SAMPLE_FIELDS = ("vulnerable_correct", "fixed_correct")
SAMPLE_LABELS = {"vulnerable_correct": "vulnerable", "fixed_correct": "fixed"}


def read_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def mean_median(values: list[float]) -> dict[str, float]:
    if not values:
        raise ValueError("Cannot summarize an empty metric")
    return {"mean": statistics.mean(values), "median": statistics.median(values)}


def valid_candidates(task: dict[str, Any]) -> list[dict[str, Any]]:
    rows = [
        row for row in task["candidates"]
        if row.get("compilation_successful") and row.get("sample_correct") is not None
    ]
    return sorted(rows, key=lambda row: (int(row["attempt"]), int(row["tokens"])))


def build_sample_records(tasks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    records = []
    for task in tasks:
        candidates = valid_candidates(task)
        if not candidates:
            raise ValueError(f"No valid sample evaluation for {task['method']}/{task['task_id']}")
        final = candidates[-1]
        paired_samples = int(task["sample_count"])
        for field in SAMPLE_FIELDS:
            final_correct = bool(final[field])
            first_correct = next((row for row in candidates if row[field]), None)
            if final_correct and first_correct is None:
                raise ValueError(f"Missing first correct candidate for {task['method']}/{task['task_id']}/{field}")
            records.append({
                "method": task["method"],
                "task_id": task["task_id"],
                "sample": SAMPLE_LABELS[field],
                "final_correct": final_correct,
                "first_correct_round": int(first_correct["attempt"]) if final_correct else None,
                # Candidate cost is shared by the paired vulnerable/fixed evaluation.
                "first_correct_tokens_normalized": (
                    float(first_correct["tokens"]) / paired_samples if final_correct else None
                ),
                "first_correct_seconds_normalized": (
                    float(first_correct["elapsed_seconds"]) / paired_samples if final_correct else None
                ),
                "all_rounds": (
                    int(first_correct["attempt"]) if final_correct else int(task["candidate_count"])
                ),
                "all_tokens_normalized": (
                    float(first_correct["tokens"]) / paired_samples
                    if final_correct else float(task["total_tokens"]) / paired_samples
                ),
                "all_seconds_normalized": (
                    float(first_correct["elapsed_seconds"]) / paired_samples
                    if final_correct else float(task["elapsed_seconds"]) / paired_samples
                ),
            })
    return records


def method_metrics(tasks: list[dict[str, Any]], samples: list[dict[str, Any]]) -> dict[str, Any]:
    successes = [task for task in tasks if task["success"]]
    correct_samples = [sample for sample in samples if sample["final_correct"]]
    rule_all_rounds = [int(task["candidate_count"]) for task in tasks]
    return {
        "rules": {
            "count": len(tasks),
            "success_count": len(successes),
            "success_rate": len(successes) / len(tasks),
            "success_rounds": mean_median([float(task["first_success_attempt"]) for task in successes]),
            "success_rounds_total": sum(int(task["first_success_attempt"]) for task in successes),
            "all_rounds": mean_median([float(value) for value in rule_all_rounds]),
            "all_rounds_total": sum(rule_all_rounds),
            "success_seconds": mean_median([float(task["first_success_seconds"]) for task in successes]),
            "success_seconds_total": sum(float(task["first_success_seconds"]) for task in successes),
            "all_seconds": mean_median([float(task["elapsed_seconds"]) for task in tasks]),
            "all_seconds_total": sum(float(task["elapsed_seconds"]) for task in tasks),
            "success_tokens": mean_median([float(task["first_success_tokens"]) for task in successes]),
            "success_tokens_total": sum(int(task["first_success_tokens"]) for task in successes),
            "all_tokens": mean_median([float(task["total_tokens"]) for task in tasks]),
            "all_tokens_total": sum(int(task["total_tokens"]) for task in tasks),
        },
        "samples": {
            "count": len(samples),
            "success_count": len(correct_samples),
            "success_rate": len(correct_samples) / len(samples),
            "success_rounds": mean_median([float(row["first_correct_round"]) for row in correct_samples]),
            "success_rounds_total": sum(int(row["first_correct_round"]) for row in correct_samples),
            "all_rounds": mean_median([float(row["all_rounds"]) for row in samples]),
            "all_rounds_total": sum(int(row["all_rounds"]) for row in samples),
            "success_seconds": mean_median([float(row["first_correct_seconds_normalized"]) for row in correct_samples]),
            "success_seconds_total": sum(float(row["first_correct_seconds_normalized"]) for row in correct_samples),
            "all_seconds": mean_median([float(row["all_seconds_normalized"]) for row in samples]),
            "all_seconds_total": sum(float(row["all_seconds_normalized"]) for row in samples),
            "success_tokens": mean_median([float(row["first_correct_tokens_normalized"]) for row in correct_samples]),
            "success_tokens_total": sum(float(row["first_correct_tokens_normalized"]) for row in correct_samples),
            "all_tokens": mean_median([float(row["all_tokens_normalized"]) for row in samples]),
            "all_tokens_total": sum(float(row["all_tokens_normalized"]) for row in samples),
        },
    }


def common_success(tasks_by_method: dict[str, list[dict[str, Any]]], samples: list[dict[str, Any]]) -> dict[str, int]:
    rule_sets = {
        method: {task["task_id"] for task in tasks if task["success"]}
        for method, tasks in tasks_by_method.items()
    }
    sample_sets = {
        method: {(row["task_id"], row["sample"]) for row in samples
                 if row["method"] == method and row["final_correct"]}
        for method in METHODS
    }
    return {
        "rules": len(rule_sets["ours_metaop"] & rule_sets["qlcoder"]),
        "samples": len(sample_sets["ours_metaop"] & sample_sets["qlcoder"]),
    }


def format_pair(pair: dict[str, float], digits: int = 2) -> str:
    return f"{pair['mean']:.{digits}f} / {pair['median']:.{digits}f}"


def format_token_pair(pair: dict[str, float]) -> str:
    return f"{pair['mean']:,.0f} / {pair['median']:,.0f}"


def format_total(value: float, digits: int = 0) -> str:
    return f"{value:,.{digits}f}"


def table_rows(metrics: dict[str, Any], common: dict[str, int]) -> list[dict[str, str]]:
    def cells(path: str, formatter) -> list[str]:
        values = []
        for method in METHODS:
            for level in ("rules", "samples"):
                item = metrics[method][level]
                value: Any = item
                for part in path.split("."):
                    value = value[part]
                values.append(formatter(value))
        return values

    rows: list[dict[str, str]] = []

    def add(dimension: str, object_name: str, view: str, metric: str, values: list[str]) -> None:
        rows.append({
            "评价维度": dimension,
            "核心对象": object_name,
            "统计视角": view,
            "具体指标": metric,
            "Ours（规则）": values[0],
            "Ours（样本）": values[1],
            "QLCoder（规则）": values[2],
            "QLCoder（样本）": values[3],
        })

    success_values = cells("success_count", lambda value: str(value))
    rate_values = []
    for method in METHODS:
        for level in ("rules", "samples"):
            item = metrics[method][level]
            rate_values.append(f"{item['success_count']}/{item['count']} ({item['success_rate']:.1%})")
    add("有效性", "任务", "整体", "第15轮累计成功率", rate_values)
    add("", "", "", "最终成功任务数", success_values)
    add("", "", "", "共同成功任务数", [str(common["rules"]), str(common["samples"]), str(common["rules"]), str(common["samples"])])

    add("轮次效率", "成功任务", "平均", "平均轮次（均值 / 中位数）", cells("success_rounds", format_pair))
    add("", "成功任务", "累计", "累计消耗轮次", cells("success_rounds_total", lambda value: format_total(value)))
    add("", "全部任务（含失败）", "平均", "平均轮次（均值 / 中位数）", cells("all_rounds", format_pair))
    add("", "全部任务（含失败）", "累计", "累计消耗轮次", cells("all_rounds_total", lambda value: format_total(value)))

    add("时间效率", "成功任务", "平均", "单任务耗时（均值 / 中位数）", cells("success_seconds", lambda value: format_pair({"mean": value["mean"] / 60, "median": value["median"] / 60}) + " min"))
    add("", "成功任务", "累计", "成功任务总耗时", cells("success_seconds_total", lambda value: f"{value / 60:.2f} min"))
    add("", "全部任务（含失败）", "平均", "单任务耗时（均值 / 中位数）", cells("all_seconds", lambda value: format_pair({"mean": value["mean"] / 60, "median": value["median"] / 60}) + " min"))
    add("", "全部任务（含失败）", "累计", "全部任务总耗时", cells("all_seconds_total", lambda value: f"{value / 60:.2f} min"))

    add("Token效率", "成功任务", "平均", "单任务Token（均值 / 中位数）", cells("success_tokens", format_token_pair))
    add("", "成功任务", "累计", "成功任务总Token", cells("success_tokens_total", lambda value: format_total(value)))
    add("", "全部任务（含失败）", "平均", "单任务Token（均值 / 中位数）", cells("all_tokens", format_token_pair))
    add("", "全部任务（含失败）", "累计", "全部任务总Token", cells("all_tokens_total", lambda value: format_total(value)))
    return rows


def write_table_csv(path: Path, rows: list[dict[str, str]]) -> None:
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def write_table_markdown(path: Path, rows: list[dict[str, str]], provenance: dict[str, Any]) -> None:
    headers = list(rows[0])
    lines = [
        "# Java Ours MetaOp 与 QLCoder 对比表",
        "",
        "| " + " | ".join(headers) + " |",
        "|" + "|".join("---" for _ in headers) + "|",
    ]
    for row in rows:
        lines.append("| " + " | ".join(row[header] for header in headers) + " |")
    lines.extend([
        "",
        "## 统计口径",
        "",
        "- 两种方法均为20个CVE、每个CVE最多15轮；样本为每个CVE的 vulnerable/fixed 配对，共40个。",
        "- 规则成功要求 vulnerable 命中且 fixed 不命中。失败规则按实际执行至第15轮的成本计入全部任务。",
        "- 样本成功集合按最终有效Checker是否判断正确确定；首次正确轮次取该最终正确样本第一次判断正确的候选轮次。",
        "- Java日志只记录一条规则联合评估两个样本的成本。样本Token和耗时采用配对归一化成本，即候选累计成本除以2；它不是单个样本的直接API计量。",
        "- 补跑合并采用每个方法、每个CVE最新且终态有效的结果。详细来源见 `../source_audit.json`。",
        "",
        f"数据生成时间：{provenance['generated_at']}",
    ])
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def curve_point(tasks: list[dict[str, Any]], budget: int) -> dict[str, Any]:
    rule_success = sum(
        task["success"] and int(task["first_success_tokens"]) <= budget
        for task in tasks
    )
    sample_correct = 0
    for task in tasks:
        eligible = [row for row in valid_candidates(task) if int(row["tokens"]) <= budget]
        if eligible:
            sample_correct += int(eligible[-1]["sample_correct"])
    return {
        "budget": budget,
        "rule_success_count": rule_success,
        "rule_success_rate": rule_success / len(tasks),
        "sample_correct_count": sample_correct,
        "sample_count": len(tasks) * 2,
        "sample_accuracy": sample_correct / (len(tasks) * 2),
    }


def compact_curve(curve: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result = []
    previous = None
    for point in curve:
        state = (point["rule_success_count"], point["sample_correct_count"])
        if state != previous or point is curve[-1]:
            result.append(point)
            previous = state
    return result


def build_curves(tasks_by_method: dict[str, list[dict[str, Any]]]) -> dict[str, list[dict[str, Any]]]:
    curves = {}
    for method, tasks in tasks_by_method.items():
        budgets = {0}
        for task in tasks:
            budgets.update(int(row["tokens"]) for row in task["candidates"] if row.get("tokens") is not None)
        curves[method] = [curve_point(tasks, budget) for budget in sorted(budgets)]
    return curves


def write_curve_markdown(
    path: Path,
    curves: dict[str, list[dict[str, Any]]],
    observed_max: dict[str, int],
) -> None:
    lines = [
        "# Java Token 首次成功覆盖曲线",
        "",
        "- 横轴：单条规则累计模型Token预算。",
        "- 上图：首次完整成功Token不超过预算的规则比例。",
        "- 下图：预算内每条规则最后一个有效Checker在40个配对样本上的微平均正确率。",
        "- 编译失败候选会消耗Token，但不会替换上一轮有效Checker。",
        "",
        "| 方法 | 最终规则覆盖 | 最终样本正确率 | 最大观测Token预算 |",
        "|---|---:|---:|---:|",
    ]
    for method in METHODS:
        endpoint = curves[method][-1]
        lines.append(
            f"| {METHOD_LABELS[method]} | {endpoint['rule_success_count']}/20 ({endpoint['rule_success_rate']:.1%}) "
            f"| {endpoint['sample_correct_count']}/40 ({endpoint['sample_accuracy']:.1%}) | {observed_max[method]:,} |"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def font_path(bold: bool = False) -> Path:
    fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    candidates = ["msyhbd.ttc", "arialbd.ttf"] if bold else ["msyh.ttc", "arial.ttf"]
    for name in candidates:
        path = fonts / name
        if path.exists():
            return path
    raise FileNotFoundError("No suitable Windows font found")


def draw_table_png(path: Path, rows: list[dict[str, str]]) -> None:
    from PIL import Image, ImageDraw, ImageFont

    headers = list(rows[0])
    widths = [180, 245, 165, 390, 285, 285, 285, 285]
    row_height = 82
    margin = 34
    width = sum(widths) + margin * 2
    height = row_height * (len(rows) + 1) + margin * 2 + 86
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    normal = ImageFont.truetype(str(font_path()), 21)
    bold = ImageFont.truetype(str(font_path(True)), 21)
    title = ImageFont.truetype(str(font_path(True)), 32)

    def wrap_text(text: str, cell_width: int, selected_font) -> str:
        if not text:
            return ""
        lines = []
        current = ""
        for char in text:
            trial = current + char
            box = draw.textbbox((0, 0), trial, font=selected_font)
            if current and box[2] - box[0] > cell_width - 16:
                lines.append(current)
                current = char
            else:
                current = trial
        if current:
            lines.append(current)
        return "\n".join(lines)

    def draw_cell_text(x: int, y: int, text: str, cell_width: int, selected_font, fill: str) -> None:
        wrapped = wrap_text(text, cell_width, selected_font)
        box = draw.multiline_textbbox((0, 0), wrapped, font=selected_font, spacing=3)
        text_height = box[3] - box[1]
        draw.multiline_text((x + 8, y + max(5, (row_height - text_height) / 2)), wrapped,
                            fill=fill, font=selected_font, spacing=3)
    draw.text((margin, 18), "Java Ours MetaOp 与 QLCoder：15轮实验统计", fill="#172033", font=title)
    top = 74
    x = margin
    for header, cell_width in zip(headers, widths):
        draw.rectangle((x, top, x + cell_width, top + row_height), fill="#465a73", outline="white", width=2)
        draw_cell_text(x, top, header, cell_width, bold, "white")
        x += cell_width
    last_dimension = None
    for index, row in enumerate(rows):
        y = top + row_height * (index + 1)
        x = margin
        dimension = row[headers[0]] or last_dimension
        if row[headers[0]]:
            last_dimension = row[headers[0]]
        fill = "#e9eef6" if index % 2 == 0 else "#f5f7fb"
        for col, (header, cell_width) in enumerate(zip(headers, widths)):
            draw.rectangle((x, y, x + cell_width, y + row_height), fill=fill, outline="white", width=2)
            text = row[header]
            if col == 0 and not text:
                text = ""
            draw_cell_text(x, y, text, cell_width, bold if col == 0 and text else normal, "#162033")
            x += cell_width
    image.save(path, format="PNG", optimize=True)


def draw_curve_png(path: Path, curves: dict[str, list[dict[str, Any]]]) -> None:
    from PIL import Image, ImageDraw, ImageFont

    width, height = 1800, 1300
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)

    def font(size: int, bold: bool = False):
        return ImageFont.truetype(str(font_path(bold)), size)

    colors = {"ours_metaop": "#16865c", "qlcoder": "#d66722"}
    left, right = 155, 70
    plot_width = width - left - right
    panels = [
        (170, 430, "Rule-level first-success coverage", "Rules completed", "rule_success_rate"),
        (695, 430, "Sample-level accuracy of latest valid checker", "Correct samples", "sample_accuracy"),
    ]
    max_budget = max(point["budget"] for curve in curves.values() for point in curve)
    draw.text((70, 42), "Java CodeQL Agent Token Efficiency", fill="#111827", font=font(36, True))
    for top, panel_height, title, ylabel, metric in panels:
        draw.text((left, top - 58), title, fill="#111827", font=font(25, True))
        for tick in range(6):
            rate = tick / 5
            y = top + panel_height - rate * panel_height
            draw.line((left, y, width - right, y), fill="#d9dde3", width=2)
            draw.text((70, y - 13), f"{rate:.0%}", fill="#4b5563", font=font(19))
        draw.line((left, top, left, top + panel_height), fill="#6b7280", width=2)
        draw.line((left, top + panel_height, width - right, top + panel_height), fill="#6b7280", width=2)
        draw.text((15, top + panel_height // 2 - 12), ylabel, fill="#374151", font=font(18))
        for method in METHODS:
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
        for index, method in enumerate(METHODS):
            x = width - right - 410
            y = top + 25 + index * 38
            draw.line((x, y + 11, x + 55, y + 11), fill=colors[method], width=6)
            draw.text((x + 70, y), METHOD_LABELS[method], fill="#1f2937", font=font(18))

    bottom = panels[-1][0] + panels[-1][1]
    for tick in range(6):
        budget = max_budget * tick / 5
        x = left + tick / 5 * plot_width
        draw.line((x, bottom, x, bottom + 9), fill="#6b7280", width=2)
        draw.text((x - 28, bottom + 17), f"{budget / 1_000_000:.1f}", fill="#4b5563", font=font(18))
    draw.text((width // 2 - 230, bottom + 58), "Per-rule cumulative model-token budget (millions)", fill="#374151", font=font(20))
    draw.text((70, height - 45), "20 CVEs / 40 paired samples / maximum 15 rounds. Each line ends at its last observed candidate token.", fill="#4b5563", font=font(16))
    image.save(path, format="PNG", optimize=True)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    payload = read_json(args.summary.resolve())
    tasks_by_method = {
        method: [task for task in payload["tasks"] if task["method"] == method]
        for method in METHODS
    }
    if any(len(tasks) != 20 for tasks in tasks_by_method.values()):
        raise ValueError({method: len(tasks) for method, tasks in tasks_by_method.items()})
    if any(int(task["max_rounds"]) != 15 for tasks in tasks_by_method.values() for task in tasks):
        raise ValueError("All selected Java tasks must use max_rounds=15")

    sample_records = build_sample_records(payload["tasks"])
    metrics = {
        method: method_metrics(
            tasks_by_method[method],
            [row for row in sample_records if row["method"] == method],
        )
        for method in METHODS
    }
    common = common_success(tasks_by_method, sample_records)
    rows = table_rows(metrics, common)
    curves = build_curves(tasks_by_method)
    observed_max = {
        method: max(int(row["tokens"]) for task in tasks for row in task["candidates"] if row.get("tokens") is not None)
        for method, tasks in tasks_by_method.items()
    }
    expected = {"ours_metaop": (19, 39), "qlcoder": (14, 34)}
    for method, endpoint in curves.items():
        actual = (endpoint[-1]["rule_success_count"], endpoint[-1]["sample_correct_count"])
        if actual != expected[method]:
            raise ValueError(f"Unexpected endpoint for {method}: {actual}, expected {expected[method]}")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    report_payload = {
        "schema_version": 1,
        "source": str(args.summary.resolve()),
        "generated_at": payload["generated_at"],
        "definitions": {
            "sample_cost": "paired rule-level candidate cost divided by two",
            "sample_success": "correct under the final valid checker",
            "sample_first_correct": "first candidate where a final-correct sample is correct",
            "curve_x": "per-rule cumulative model-token budget",
        },
        "common_success": common,
        "metrics": metrics,
        "sample_records": sample_records,
        "table": rows,
        "curves": {method: compact_curve(curve) for method, curve in curves.items()},
        "max_observed_token_budget": observed_max,
    }
    (args.output_dir / "java_comparison_metrics.json").write_text(
        json.dumps(report_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    write_table_csv(args.output_dir / "java_comparison_table.csv", rows)
    write_table_markdown(args.output_dir / "java_comparison_table.md", rows, payload)
    draw_table_png(args.output_dir / "java_comparison_table.png", rows)
    write_curve_markdown(args.output_dir / "java_token_budget_curves.md", curves, observed_max)
    (args.output_dir / "java_token_budget_curves.json").write_text(
        json.dumps({method: compact_curve(curve) for method, curve in curves.items()}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    draw_curve_png(args.output_dir / "java_token_budget_curves.png", curves)
    print(f"Report: {args.output_dir.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
