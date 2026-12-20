#!/usr/bin/env python3
"""Generate the six token-efficiency figures defined in token实验指标.docx."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

from plot_python_token_budget_curves import (
    candidate_token,
    load_auto,
    load_ours,
    read_json,
    read_jsonl,
    task_sample_count,
)


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PY_AUTO = REPO_ROOT / "output/token/first-success-all-20261204-151039-063732/python/autochecker_metaop"
DEFAULT_PY_OURS = REPO_ROOT / "output/token/curated-20261206-185441/python-ours_metaop/index.json"
DEFAULT_JAVA = REPO_ROOT / "output/token/java-latest/summary.json"
DEFAULT_OUTPUT = REPO_ROOT / "output/token/token-efficiency-schemes-20261208"

COLORS = {"ours": "#16865c", "baseline": "#d66722"}
FIXED_STEP = 50_000
MARGINAL_WINDOW = 500_000


def font_path(bold: bool = False) -> Path:
    fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    names = ["msyhbd.ttc", "arialbd.ttf"] if bold else ["msyh.ttc", "arial.ttf"]
    for name in names:
        path = fonts / name
        if path.exists():
            return path
    raise FileNotFoundError("No suitable Windows font found")


def result_total(result: dict[str, Any]) -> tuple[int, bool]:
    if result.get("total_tokens") is not None:
        return int(result["total_tokens"]), bool(result.get("usage_complete", True))
    if result.get("observed_total_tokens") is not None:
        return int(result["observed_total_tokens"]), False
    raise ValueError(f"Result has no token total: {result}")


def cost_points(events: list[dict[str, Any]], final_token: int, final_exact: bool) -> list[dict[str, Any]]:
    points: dict[int, bool] = {0: True}
    cumulative_usage = 0
    cumulative_exact = True
    for event in events:
        if event.get("event") == "usage":
            value = event.get("total_tokens")
            exact = bool(event.get("usage_complete", True)) and value is not None
            if value is None:
                value = event.get("observed_total_tokens")
                exact = False
            if value is not None:
                cumulative_usage += int(value)
                cumulative_exact = cumulative_exact and exact
                points[cumulative_usage] = points.get(cumulative_usage, False) or cumulative_exact
        elif event.get("event") == "candidate":
            value, exact = candidate_token(event)
            if value is not None:
                cumulative_usage = max(cumulative_usage, value)
                cumulative_exact = exact
                points[value] = points.get(value, False) or exact
    points[final_token] = points.get(final_token, False) or final_exact
    return [{"token": token, "exact": points[token]} for token in sorted(points)]


def enrich_python_trace(trace: dict[str, Any]) -> dict[str, Any]:
    result_path = Path(trace["source"])
    result = read_json(result_path)
    events = read_jsonl(result_path.parent / "events.jsonl")
    final_token, final_exact = result_total(result)
    trace = dict(trace)
    trace.update({
        "sample_count": task_sample_count(trace),
        "final_token": final_token,
        "final_exact": final_exact,
        "cost_points": cost_points(events, final_token, final_exact),
    })
    return trace


def load_python_dataset(auto_root: Path, ours_index: Path) -> dict[str, Any]:
    auto, auto_inexact = load_auto(auto_root)
    ours, replacements = load_ours(ours_index)
    if set(auto) != set(ours) or len(auto) != 29:
        raise ValueError("Python methods do not contain the same 29 rules")
    methods = {
        "ours": {key: enrich_python_trace(value) for key, value in ours.items()},
        "baseline": {key: enrich_python_trace(value) for key, value in auto.items()},
    }
    return {
        "language": "Python",
        "rule_count": 29,
        "sample_count": 222,
        "labels": {
            "ours": "Ours MetaOp",
            "baseline": "AutoChecker（原始+失败续跑）" if auto_root.is_file() else "AutoChecker（原始实验）",
        },
        "methods": methods,
        "sources": {
            "ours": str(ours_index.resolve()),
            "baseline": str(auto_root.resolve()),
            "ours_replacements": replacements,
        },
        "inexact_source_points": auto_inexact,
    }


def load_java_dataset(summary_path: Path) -> dict[str, Any]:
    payload = read_json(summary_path)
    methods: dict[str, dict[str, Any]] = {"ours": {}, "baseline": {}}
    mapping = {"ours_metaop": "ours", "qlcoder": "baseline"}
    for task in payload["tasks"]:
        method = mapping[task["method"]]
        task_dir = summary_path.parent / task["method"] / task["task_id"]
        events = read_jsonl(task_dir / "events.jsonl")
        candidates = []
        for row in task["candidates"]:
            candidates.append({
                "index": int(row["attempt"]),
                "token": int(row["tokens"]),
                "token_exact": bool(row.get("usage_complete", True)),
                "success": bool(row["success"]),
                "valid": bool(row.get("compilation_successful")) and row.get("sample_correct") is not None,
                "correct": int(row["sample_correct"]) if row.get("sample_correct") is not None else None,
                "samples": 2,
            })
        final_token = int(task["total_tokens"])
        final_exact = bool(task.get("usage_complete", True))
        methods[method][task["task_id"]] = {
            "task_id": task["task_id"],
            "status": task["status"],
            "source": task["source"],
            "sample_count": 2,
            "final_token": final_token,
            "final_exact": final_exact,
            "candidates": candidates,
            "cost_points": cost_points(events, final_token, final_exact),
        }
    if any(len(tasks) != 20 for tasks in methods.values()):
        raise ValueError({method: len(tasks) for method, tasks in methods.items()})
    return {
        "language": "Java",
        "rule_count": 20,
        "sample_count": 40,
        "labels": {"ours": "Ours MetaOp", "baseline": "QLCoder"},
        "methods": methods,
        "sources": {"summary": str(summary_path.resolve())},
        "inexact_source_points": [],
    }


def latest_at(points: list[dict[str, Any]], budget: int) -> dict[str, Any]:
    selected = points[0]
    for point in points:
        if int(point["token"]) > budget:
            break
        selected = point
    return selected


def state_at_budget(traces: dict[str, Any], budget: int, rule_count: int, sample_count: int) -> dict[str, Any]:
    success_count = 0
    correct_count = 0
    total_cost = 0
    aggregate_exact = True
    for trace in traces.values():
        eligible = [row for row in trace["candidates"] if int(row["token"]) <= budget]
        if any(bool(row["success"]) for row in eligible):
            success_count += 1
        valid = [row for row in eligible if row["valid"]]
        if valid:
            correct_count += int(valid[-1]["correct"])
        cost = latest_at(trace["cost_points"], budget)
        total_cost += int(cost["token"])
        aggregate_exact = aggregate_exact and bool(cost["exact"])
    return {
        "budget": budget,
        "aggregate_token": total_cost,
        "aggregate_token_exact": aggregate_exact,
        "rule_success_count": success_count,
        "rule_success_rate": success_count / rule_count,
        "sample_correct_count": correct_count,
        "sample_accuracy": correct_count / sample_count,
    }


def sampling_budgets(traces: dict[str, Any]) -> list[int]:
    actual = {0}
    maximum = 0
    for trace in traces.values():
        maximum = max(maximum, int(trace["final_token"]))
        actual.update(int(row["token"]) for row in trace["cost_points"])
        actual.update(int(row["token"]) for row in trace["candidates"])
    fixed = set(range(0, maximum + FIXED_STEP, FIXED_STEP))
    fixed.add(maximum)
    return sorted(actual | fixed)


def build_full_curves(dataset: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    return {
        method: [
            state_at_budget(traces, budget, dataset["rule_count"], dataset["sample_count"])
            for budget in sampling_budgets(traces)
        ]
        for method, traces in dataset["methods"].items()
    }


def compact(points: list[dict[str, Any]], keys: tuple[str, ...]) -> list[dict[str, Any]]:
    result = []
    previous = None
    for point in points:
        state = tuple(point[key] for key in keys)
        if state != previous or point is points[-1]:
            result.append(point)
            previous = state
    return result


def scheme1_data(dataset: dict[str, Any], curves: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    result = {}
    for method, points in curves.items():
        observed_maximum = max(
            int(trace["final_token"])
            for trace in dataset["methods"][method].values()
        )
        observed = [point for point in points if int(point["budget"]) <= observed_maximum]
        result[method] = compact(observed, ("rule_success_count", "sample_correct_count"))
    return result


def scheme2_data(curves: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    result = {}
    for method, points in curves.items():
        rows = []
        last = None
        for point in points:
            state = (
                point["aggregate_token"], point["rule_success_count"],
                point["sample_correct_count"], point["aggregate_token_exact"],
            )
            if state != last or point is points[-1]:
                rows.append(point)
                last = state
        result[method] = rows
    return result


def scheme3_data(dataset: dict[str, Any], curves: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    maximum = max(points[-1]["budget"] for points in curves.values())
    windows = list(range(0, maximum + MARGINAL_WINDOW, MARGINAL_WINDOW))
    if maximum not in windows:
        windows.append(maximum)
    windows = sorted(set(value for value in windows if value <= maximum) | {maximum})
    for method, points in curves.items():
        rule_rows = []
        last_success = 0
        last_success_cost = 0
        last_success_exact = True
        for point in points:
            current = int(point["rule_success_count"])
            if current <= last_success:
                continue
            gain = current - last_success
            delta_cost = int(point["aggregate_token"]) - last_success_cost
            marginal = delta_cost / gain
            exact = bool(point["aggregate_token_exact"]) and last_success_exact
            for rank in range(last_success + 1, current + 1):
                rule_rows.append({
                    "success_count": rank,
                    "budget": int(point["budget"]),
                    "aggregate_token": int(point["aggregate_token"]),
                    "new_successes_in_checkpoint": gain,
                    "marginal_token_per_rule": marginal,
                    "token_exact": exact,
                })
            last_success = current
            last_success_cost = int(point["aggregate_token"])
            last_success_exact = bool(point["aggregate_token_exact"])
        final = points[-1]
        trailing = int(final["aggregate_token"]) - last_success_cost

        sampled = []
        for budget in windows:
            selected = points[0]
            for point in points:
                if int(point["budget"]) > budget:
                    break
                selected = point
            sampled.append(selected)
        sample_rows = []
        for previous, current in zip(sampled, sampled[1:]):
            delta_cost = int(current["aggregate_token"]) - int(previous["aggregate_token"])
            delta_correct = int(current["sample_correct_count"]) - int(previous["sample_correct_count"])
            if delta_cost == 0:
                continue
            status = "improvement" if delta_correct > 0 else "no_gain" if delta_correct == 0 else "regression"
            sample_rows.append({
                "budget_from": int(previous["budget"]),
                "budget_to": int(current["budget"]),
                "aggregate_token": int(current["aggregate_token"]),
                "delta_token": delta_cost,
                "correct_before": int(previous["sample_correct_count"]),
                "correct_after": int(current["sample_correct_count"]),
                "delta_correct": delta_correct,
                "status": status,
                "marginal_token_per_sample": delta_cost / delta_correct if delta_correct != 0 else None,
                "token_exact": bool(previous["aggregate_token_exact"]) and bool(current["aggregate_token_exact"]),
            })
        result[method] = {
            "rule_marginal": rule_rows,
            "sample_marginal": sample_rows,
            "trailing_token_without_new_rule": trailing,
            "final_aggregate_token": int(final["aggregate_token"]),
            "final_aggregate_token_exact": bool(final["aggregate_token_exact"]),
        }
    return result


def step_coordinates(points: list[dict[str, Any]], x_key: str, y_key: str, x_scale, y_scale) -> list[tuple[float, float]]:
    coords = []
    previous_y = None
    for point in points:
        x = x_scale(float(point[x_key]))
        y = y_scale(float(point[y_key]))
        if previous_y is not None:
            coords.append((x, previous_y))
        coords.append((x, y))
        previous_y = y
    return coords


def draw_scheme12(path: Path, dataset: dict[str, Any], data: dict[str, Any], scheme: int) -> None:
    from PIL import Image, ImageDraw, ImageFont

    width, height = 1800, 1300
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)

    def font(size: int, bold: bool = False):
        return ImageFont.truetype(str(font_path(bold)), size)

    labels = dataset["labels"]
    order = tuple(dataset.get("plot_order", ("ours", "baseline")))
    colors = {**COLORS, **dataset.get("colors", {})}
    left, right = 165, 70
    plot_width = width - left - right
    panels = [
        (175, 405, "规则级：首次完全成功覆盖率", "成功规则比例", "rule_success_rate"),
        (710, 405, "样本级：最新有效 Checker 当前正确率", "当前正确样本比例", "sample_accuracy"),
    ]
    x_key = "budget" if scheme == 1 else "aggregate_token"
    x_max = max(float(point[x_key]) for rows in data.values() for point in rows)
    title = f"{dataset['language']} Token 效率：方案{scheme}"
    subtitle = (
        "单规则累计 Token 预算 → 规则覆盖与当前样本正确率"
        if scheme == 1 else
        "全部规则实际累计 Token（含失败）→ 规则覆盖与当前样本正确率"
    )
    draw.text((70, 42), title, fill="#111827", font=font(36, True))
    draw.text((70, 96), subtitle, fill="#4b5563", font=font(21))
    for top, panel_height, panel_title, ylabel, metric in panels:
        draw.text((left, top - 50), panel_title, fill="#111827", font=font(25, True))
        for tick in range(6):
            ratio = tick / 5
            y = top + panel_height - ratio * panel_height
            draw.line((left, y, width - right, y), fill="#d9dde3", width=2)
            draw.text((70, y - 13), f"{ratio:.0%}", fill="#4b5563", font=font(18))
        draw.line((left, top, left, top + panel_height), fill="#6b7280", width=2)
        draw.line((left, top + panel_height, width - right, top + panel_height), fill="#6b7280", width=2)
        draw.text((12, top + panel_height // 2 - 12), ylabel, fill="#374151", font=font(17))
        x_scale = lambda value: left + value / x_max * plot_width if x_max else left
        y_scale = lambda value: top + panel_height - value * panel_height
        for method in order:
            if not data[method]:
                continue
            coords = step_coordinates(data[method], x_key, metric, x_scale, y_scale)
            draw.line(coords, fill=colors[method], width=5, joint="curve")
            end_x, end_y = coords[-1]
            draw.ellipse((end_x - 6, end_y - 6, end_x + 6, end_y + 6), fill=colors[method])
        for index, method in enumerate(order):
            x = width - right - 465
            y = top + 22 + index * 38
            draw.line((x, y + 10, x + 55, y + 10), fill=colors[method], width=5)
            draw.text((x + 70, y), labels[method], fill="#1f2937", font=font(18))
    bottom = panels[-1][0] + panels[-1][1]
    for tick in range(6):
        value = x_max * tick / 5
        x = left + tick / 5 * plot_width
        draw.line((x, bottom, x, bottom + 8), fill="#6b7280", width=2)
        draw.text((x - 30, bottom + 15), f"{value / 1_000_000:.1f}", fill="#4b5563", font=font(18))
    xlabel = "单规则累计模型 Token 预算（百万）" if scheme == 1 else "全部规则实际累计模型 Token（百万，含失败任务）"
    draw.text((width // 2 - 240, bottom + 55), xlabel, fill="#374151", font=font(20))
    inexact = len(dataset["inexact_source_points"])
    footnote = (
        f"{dataset['rule_count']}条规则 / {dataset['sample_count']}个样本；固定0.05M预算点与真实Token事件点；阶梯状态，无线性插值。"
        + (" 各方法曲线止于自身最大实测单规则Token。" if scheme == 1 else "")
        + (f" AutoChecker有{inexact}个候选Token为网络异常后的观测下界。" if inexact else " 所有选中Token记录完整。")
    )
    footnote = dataset.get("footnote", footnote)
    draw.text((70, height - 43), footnote, fill="#4b5563", font=font(15))
    image.save(path, format="PNG", optimize=True)


def draw_scheme3(path: Path, dataset: dict[str, Any], data: dict[str, Any]) -> None:
    from PIL import Image, ImageDraw, ImageFont

    width, height = 1800, 1370
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)

    def font(size: int, bold: bool = False):
        return ImageFont.truetype(str(font_path(bold)), size)

    labels = dataset["labels"]
    order = tuple(dataset.get("plot_order", ("ours", "baseline")))
    colors = {**COLORS, **dataset.get("colors", {})}
    left, right = 170, 70
    plot_width = width - left - right
    draw.text((70, 42), f"{dataset['language']} Token 效率：方案3", fill="#111827", font=font(36, True))
    draw.text((70, 96), "全部任务成本下的新增成功规则边际成本与样本净改善成本", fill="#4b5563", font=font(21))

    top, panel_height = 185, 400
    draw.text((left, top - 50), "规则级：每新增一条成功规则的边际 Token 成本", fill="#111827", font=font(25, True))
    max_rank = max(
        row["success_count"]
        for method in data
        for row in data[method]["rule_marginal"]
    )
    max_rule_y = max(row["marginal_token_per_rule"] for method in data for row in data[method]["rule_marginal"]) * 1.08
    for tick in range(6):
        ratio = tick / 5
        y = top + panel_height - ratio * panel_height
        draw.line((left, y, width - right, y), fill="#d9dde3", width=2)
        draw.text((55, y - 13), f"{max_rule_y * ratio / 1_000_000:.1f}", fill="#4b5563", font=font(18))
    draw.line((left, top, left, top + panel_height), fill="#6b7280", width=2)
    draw.line((left, top + panel_height, width - right, top + panel_height), fill="#6b7280", width=2)
    draw.text((8, top + panel_height // 2 - 12), "百万Token/新增规则", fill="#374151", font=font(16))
    for method in order:
        coords = []
        for row in data[method]["rule_marginal"]:
            x = left + (row["success_count"] - 1) / max(1, max_rank - 1) * plot_width
            y = top + panel_height - row["marginal_token_per_rule"] / max_rule_y * panel_height
            coords.append((x, y))
            radius = 6
            if row["token_exact"]:
                draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=colors[method], outline="white", width=2)
            else:
                draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill="white", outline=colors[method], width=3)
        if len(coords) > 1:
            draw.line(coords, fill=colors[method], width=4)
    for rank in range(1, max_rank + 1):
        x = left + (rank - 1) / max(1, max_rank - 1) * plot_width
        if rank == 1 or rank % 2 == 0 or rank == max_rank:
            draw.text((x - 8, top + panel_height + 14), str(rank), fill="#4b5563", font=font(16))
    draw.text((width // 2 - 120, top + panel_height + 52), "累计成功规则数", fill="#374151", font=font(20))
    for index, method in enumerate(order):
        x = width - right - 460
        y = top + 20 + index * 38
        draw.line((x, y + 10, x + 55, y + 10), fill=colors[method], width=5)
        draw.text((x + 70, y), labels[method], fill="#1f2937", font=font(18))

    lower_top, lower_height = 765, 405
    draw.text((left, lower_top - 50), "样本级：0.5M单规则预算窗口内的净改善成本", fill="#111827", font=font(25, True))
    finite = [row["marginal_token_per_sample"] for method in data
              for row in data[method]["sample_marginal"]
              if row["marginal_token_per_sample"] is not None]
    low, high = min([0, *finite]), max([0, *finite])
    span = high - low or 1
    low = low - span * 0.08 if low < 0 else 0
    high += span * 0.08
    max_cost = max(data[method]["final_aggregate_token"] for method in data)
    y_scale = lambda v: lower_top + lower_height - (v-low)/(high-low)*lower_height
    ticks = sorted(set([low+(high-low)*i/5 for i in range(6)] + [0]))
    for value in ticks:
        y = y_scale(value)
        draw.line((left,y,width-right,y), fill="#6b7280" if value == 0 else "#d9dde3", width=2)
        draw.text((55,y-13), f"{value/1_000_000:.2f}", fill="#4b5563", font=font(18))
    draw.line((left,lower_top,left,lower_top+lower_height), fill="#6b7280", width=2)
    draw.text((8,lower_top+lower_height//2-12), "百万Token/净增样本", fill="#374151", font=font(16))
    for method in order:
        points = []
        for row in data[method]["sample_marginal"]:
            value = row["marginal_token_per_sample"]
            if value is None:
                continue
            x = left + row["aggregate_token"] / max_cost * plot_width
            points.append((x,y_scale(value),row["token_exact"]))
        if len(points) > 1:
            draw.line([(x,y) for x,y,_ in points], fill=colors[method], width=3)
        for x,y,exact in points:
            draw.ellipse((x-6,y-6,x+6,y+6), fill=colors[method] if exact else "white", outline=colors[method], width=2)
    for tick in range(6):
        value = max_cost * tick / 5
        x = left + tick / 5 * plot_width
        draw.text((x - 30, lower_top + lower_height + 15), f"{value / 1_000_000:.1f}", fill="#4b5563", font=font(18))
    draw.text((width // 2 - 245, lower_top + lower_height + 55), "全部规则实际累计模型 Token（百万，含失败任务）", fill="#374151", font=font(20))
    trailing = "；".join(
        f"{labels[method]}末次成功后额外{data[method]['trailing_token_without_new_rule'] / 1_000_000:.2f}M"
        for method in order
    )
    footnote = f"ΔC/ΔQ保留正负值；ΔQ=0为空值；连线仅连接有效点，不表示中间测量。{trailing}。"
    footnote = dataset.get("scheme3_footnote", dataset.get("footnote", footnote))
    draw.text((70, height - 40), footnote, fill="#4b5563", font=font(15))
    image.save(path, format="PNG", optimize=True)


def write_markdown(path: Path, dataset: dict[str, Any], scheme: int, payload: dict[str, Any]) -> None:
    lines = [
        f"# {dataset['language']} Token效率方案{scheme}", "",
        f"规则数：{dataset['rule_count']}；样本数：{dataset['sample_count']}。", "",
        "## 数据来源", "", "```json", json.dumps(dataset["sources"], ensure_ascii=False, indent=2), "```", "",
        "## 统计口径", "",
    ]
    if scheme == 1:
        lines += [
            "- 横轴为单规则累计Token预算。",
            "- 上图为首次完全成功规则比例；下图为各规则最新有效Checker的当前样本正确率。",
            "- 固定0.05M预算点与真实Token事件点合并；阶梯状态，不进行线性插值。",
        ]
    elif scheme == 2:
        lines += [
            "- 横轴为全部规则实际累计Token，包含成功、失败、编译失败和重试成本。",
            "- 纵轴分别为首次成功规则比例和最新有效Checker当前样本正确率。",
            "- 使用与方案一相同的单规则预算检查点推进所有规则。",
        ]
    else:
        lines += [
            "- 规则级边际成本来自方案二：没有新增成功规则期间的成本累计到下一次成功。",
            "- 样本级使用0.5M单规则预算窗口，ΔQ非零时计算带符号的ΔC/ΔQ。",
            "- ΔQ=0保留为null；负值表示正确样本数下降，并非Token退款。连线仅作视觉引导。",
        ]
    lines += ["", "## 审计摘要", "", "```json", json.dumps(payload.get("audit", {}), ensure_ascii=False, indent=2), "```", ""]
    path.write_text("\n".join(lines), encoding="utf-8")


def generate(dataset: dict[str, Any], output_root: Path) -> list[Path]:
    language_dir = output_root / dataset["language"].lower()
    language_dir.mkdir(parents=True, exist_ok=True)
    full = build_full_curves(dataset)
    scheme1 = scheme1_data(dataset, full)
    scheme2 = scheme2_data(full)
    scheme3 = scheme3_data(dataset, full)
    common_audit = {
        "fixed_budget_step": FIXED_STEP,
        "marginal_budget_window": MARGINAL_WINDOW,
        "inexact_source_point_count": len(dataset["inexact_source_points"]),
        "endpoints": {
            method: {
                "rules": full[method][-1]["rule_success_count"],
                "samples": full[method][-1]["sample_correct_count"],
                "aggregate_token": full[method][-1]["aggregate_token"],
                "aggregate_token_exact": full[method][-1]["aggregate_token_exact"],
            }
            for method in ("ours", "baseline")
        },
    }
    outputs = []
    for number, data in ((1, scheme1), (2, scheme2), (3, scheme3)):
        payload = {
            "schema_version": 1,
            "language": dataset["language"],
            "scheme": number,
            "definitions_source": "D:/other/inclassProject/other_file/token实验指标.docx",
            "sources": dataset["sources"],
            "audit": common_audit,
            "data": data,
        }
        json_path = language_dir / f"scheme{number}.json"
        md_path = language_dir / f"scheme{number}.md"
        png_path = language_dir / f"scheme{number}.png"
        json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        write_markdown(md_path, dataset, number, payload)
        if number in (1, 2):
            draw_scheme12(png_path, dataset, data, number)
        else:
            draw_scheme3(png_path, dataset, data)
        outputs.append(png_path)
    return outputs


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--python-auto", type=Path, default=DEFAULT_PY_AUTO)
    parser.add_argument("--python-ours", type=Path, default=DEFAULT_PY_OURS)
    parser.add_argument("--java-summary", type=Path, default=DEFAULT_JAVA)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--languages", nargs="+", choices=("python", "java"),
                        default=("python", "java"))
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    datasets = []
    if "python" in args.languages:
        datasets.append(load_python_dataset(args.python_auto.resolve(), args.python_ours.resolve()))
    if "java" in args.languages:
        datasets.append(load_java_dataset(args.java_summary.resolve()))
    outputs = []
    for dataset in datasets:
        outputs.extend(generate(dataset, args.output_dir.resolve()))
    manifest = {
        "generated_from": "D:/other/inclassProject/other_file/token实验指标.docx",
        "images": [str(path) for path in outputs],
    }
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for path in outputs:
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
