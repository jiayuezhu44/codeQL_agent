"""Generate the final all-success Python Ours vs AutoChecker comparison table."""

from __future__ import annotations

import argparse
import csv
import json
import statistics
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from report_python_autochecker_continuation import method_records, metrics


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INDEX_DIR = ROOT / "output/token/python-autochecker-final-overlay-20261214"
DEFAULT_OUTPUT = ROOT / "output/token/python-final-complete-table-20261215"


def number_pair(value: dict[str, float], digits: int = 2) -> str:
    return f"{value['mean']:,.{digits}f} / {value['median']:,.{digits}f}"


def minutes_pair(value: dict[str, float]) -> str:
    return number_pair({"mean": value["mean"] / 60, "median": value["median"] / 60}) + " min"


def rate(count: int, total: int) -> str:
    return f"{count}/{total} ({count / total:.1%})"


def build_rows(all_metrics: dict[str, Any]) -> list[dict[str, str]]:
    columns = ("Ours（规则）", "Ours（样本）", "Auto（规则）", "Auto（样本）")
    rows: list[dict[str, str]] = []

    def add(dimension: str, obj: str, view: str, metric: str, values: list[str]) -> None:
        row = {"评价维度": dimension, "核心对象": obj, "统计视角": view, "具体指标": metric}
        row.update(dict(zip(columns, values)))
        rows.append(row)

    ours_rule = all_metrics["ours"]["rules"]
    ours_sample = all_metrics["ours"]["samples"]
    auto_rule = all_metrics["auto"]["rules"]
    auto_sample = all_metrics["auto"]["samples"]
    levels = (ours_rule, ours_sample, auto_rule, auto_sample)

    add("有效性", "任务", "整体", "最终累计成功率", [
        rate(ours_rule["success_count"], ours_rule["count"]),
        rate(ours_sample["success_count"], ours_sample["count"]),
        rate(auto_rule["success_count"], auto_rule["count"]),
        rate(auto_sample["success_count"], auto_sample["count"]),
    ])
    add("", "", "", "最终成功任务数", [
        f"{ours_rule['success_count']}/{ours_rule['count']}",
        f"{ours_sample['success_count']}/{ours_sample['count']}",
        f"{auto_rule['success_count']}/{auto_rule['count']}",
        f"{auto_sample['success_count']}/{auto_sample['count']}",
    ])
    add("", "", "", "共同成功任务数", ["29/29", "222/222", "29/29", "222/222"])

    add("轮次效率", "成功任务", "平均", "首次成功候选序号（均值 / 中位数）", [
        number_pair(value["success_rounds"]) for value in levels
    ])
    add("", "成功任务", "累计", "累计首次成功候选序号", [
        f"{value['success_rounds_total']:,}" for value in levels
    ])
    add("", "全部任务（含失败）", "平均", "最终候选数量（均值 / 中位数）", [
        number_pair(value["all_rounds"]) for value in levels
    ])
    add("", "全部任务（含失败）", "累计", "累计最终候选数量", [
        f"{value['all_rounds_total']:,}" for value in levels
    ])

    add("时间效率", "成功任务", "平均", "首次成功耗时（均值 / 中位数）", [
        minutes_pair(value["success_seconds"]) for value in levels
    ])
    add("", "成功任务", "累计", "首次成功总耗时", [
        f"{value['success_seconds_total'] / 60:,.2f} min" for value in levels
    ])
    add("", "全部任务（含失败）", "平均", "最终耗时（均值 / 中位数）", [
        minutes_pair(value["all_seconds"]) for value in levels
    ])
    add("", "全部任务（含失败）", "累计", "最终总耗时", [
        f"{value['all_seconds_total'] / 60:,.2f} min" for value in levels
    ])

    add("Token效率", "成功任务", "平均", "首次成功 Token（均值 / 中位数）", [
        number_pair(value["success_tokens"]) + ("*" if index >= 2 else "")
        for index, value in enumerate(levels)
    ])
    add("", "成功任务", "累计", "首次成功总 Token", [
        f"{value['success_tokens_total']:,.0f}" + ("*" if index >= 2 else "")
        for index, value in enumerate(levels)
    ])
    add("", "全部任务（含失败）", "平均", "最终 Token（均值 / 中位数）", [
        number_pair(value["all_tokens"]) + ("*" if index >= 2 else "")
        for index, value in enumerate(levels)
    ])
    add("", "全部任务（含失败）", "累计", "最终总 Token", [
        f"{value['all_tokens_total']:,.0f}" + ("*" if index >= 2 else "")
        for index, value in enumerate(levels)
    ])
    return rows


def write_csv(rows: list[dict[str, str]], path: Path) -> None:
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def write_markdown(rows: list[dict[str, str]], path: Path, notes: list[str]) -> None:
    headers = list(rows[0])
    lines = [
        "# Python Ours 与 AutoChecker 最终完整实验结果",
        "",
        "| " + " | ".join(headers) + " |",
        "|" + "|".join("---" for _ in headers) + "|",
    ]
    lines.extend("| " + " | ".join(row[key] for key in headers) + " |" for row in rows)
    lines.extend(["", "## 统计说明", ""])
    lines.extend(f"- {note}" for note in notes)
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ours-index", type=Path, default=DEFAULT_INDEX_DIR / "merged_ours_final_index.json")
    parser.add_argument("--auto-index", type=Path, default=DEFAULT_INDEX_DIR / "merged_autochecker_final_index.json")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    ours_records, ours_notes = method_records(args.ours_index.resolve(), True)
    auto_records, auto_notes = method_records(args.auto_index.resolve(), False)
    by_method = {"ours": ours_records, "auto": auto_records}
    all_metrics = {method: metrics(records) for method, records in by_method.items()}
    rows = build_rows(all_metrics)

    auto_missing_calls = sum(row["missing_token_calls"] for row in auto_records)
    auto_imputed_tokens = sum(row["imputed_tokens"] for row in auto_records)
    auto_observed_tokens = sum(row["observed_tokens"] for row in auto_records)
    notes = [
        "最终状态：两种方法均达到 29/29 条规则成功、222/222 个样本正确。",
        "轮次以候选 Checker 序号/数量统计；续跑结果中的候选数量、耗时和 Token 均为从初始实验开始的累计值。",
        f"AutoChecker 有 {auto_missing_calls} 次调用缺少 Token 记录，按用户指定口径使用上一条已知调用 Token 填补，共填补 {auto_imputed_tokens:,} Token；观测值为 {auto_observed_tokens:,}，填补后为 {all_metrics['auto']['rules']['all_tokens_total']:,}。",
        "带 * 的 AutoChecker Token 指标包含上述填补值；Ours Token 记录完整。",
        "由于所有任务最终均成功，成功任务与全部任务的轮次和 Token 汇总相同；耗时存在成功判定后的少量收尾时间，因此两组耗时有极小差异。",
    ]

    conclusions = {
        "effectiveness": "最终两种方法均达到 29/29 条规则和 222/222 个样本，最终有效性持平。",
        "rounds": (
            f"Ours 累计使用 {all_metrics['ours']['rules']['all_rounds_total']} 个候选，"
            f"AutoChecker 使用 {all_metrics['auto']['rules']['all_rounds_total']} 个；"
            f"Ours 少 {1 - all_metrics['ours']['rules']['all_rounds_total'] / all_metrics['auto']['rules']['all_rounds_total']:.1%}。"
        ),
        "time": (
            f"Ours 最终总耗时 {all_metrics['ours']['rules']['all_seconds_total'] / 60:.2f} 分钟，"
            f"AutoChecker 为 {all_metrics['auto']['rules']['all_seconds_total'] / 60:.2f} 分钟；"
            f"Ours 少 {1 - all_metrics['ours']['rules']['all_seconds_total'] / all_metrics['auto']['rules']['all_seconds_total']:.1%}。"
        ),
        "tokens": (
            f"Ours 最终总 Token 为 {all_metrics['ours']['rules']['all_tokens_total']:,}，"
            f"AutoChecker 填补后为 {all_metrics['auto']['rules']['all_tokens_total']:,}；"
            f"Ours 是 AutoChecker 的 {all_metrics['ours']['rules']['all_tokens_total'] / all_metrics['auto']['rules']['all_tokens_total']:.2f} 倍。"
        ),
    }
    audit = {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "sources": {"ours": str(args.ours_index.resolve()), "auto": str(args.auto_index.resolve())},
        "token_fill_policy": "Missing AutoChecker per-call Token uses the immediately preceding known per-call Token.",
        "auto_observed_tokens": auto_observed_tokens,
        "auto_missing_token_calls": auto_missing_calls,
        "auto_imputed_tokens": auto_imputed_tokens,
        "metrics": all_metrics,
        "loader_notes": {"ours": ours_notes, "auto": auto_notes},
        "conclusions": conclusions,
    }

    write_csv(rows, output / "comparison_table.csv")
    write_markdown(rows, output / "comparison_table.md", notes)
    (output / "comparison_table.json").write_text(
        json.dumps({"rows": rows, "notes": notes, "audit": audit}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    with (output / "per_task.csv").open("w", newline="", encoding="utf-8-sig") as handle:
        fields = list(ours_records[0])
        writer = csv.DictWriter(handle, fieldnames=["method", *fields])
        writer.writeheader()
        for method, records in by_method.items():
            for record in records:
                writer.writerow({"method": method, **record})
    (output / "ppt_replacement_text.md").write_text(
        "# PPT 建议替换文字\n\n"
        "实验：Ours datasets + AutoChecker workflow + Ours MetaOp（Python，CodeQL tool，5.6-luna，持续续跑至全部样本正确）\n\n"
        "## 实验结论\n\n"
        f"1. 有效性：{conclusions['effectiveness']}\n"
        f"2. 轮次效率：{conclusions['rounds']}\n"
        f"3. 时间效率：{conclusions['time']}\n"
        f"4. Token 开销：{conclusions['tokens']}\n\n"
        "注：AutoChecker 的 27 次缺失 Token 调用按上一条已知调用值填补。\n",
        encoding="utf-8",
    )
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
