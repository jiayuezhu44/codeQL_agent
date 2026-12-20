"""Summarize final AutoChecker rule and sample long-tail distribution."""

from __future__ import annotations

import argparse
import csv
import json
import statistics
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TABLE = ROOT / "output/token/python-final-complete-table-20261215/per_task.csv"
DEFAULT_SCHEME1 = ROOT / "output/token/python-autochecker-final-only-20261215/scheme1.json"
DEFAULT_OUTPUT = ROOT / "output/token/python-final-complete-table-20261215"


def read_rows(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = [row for row in csv.DictReader(handle) if row["method"] == "auto"]
    for row in rows:
        for key in ("sample_count", "first_round", "first_tokens", "missing_token_calls", "imputed_tokens"):
            row[key] = int(row[key])
    return sorted(rows, key=lambda row: row["first_tokens"], reverse=True)


def milestone(curve: list[dict[str, Any]], budget: int) -> dict[str, Any]:
    eligible = [row for row in curve if int(row["budget"]) <= budget]
    row = eligible[-1]
    return {
        "budget": budget,
        "actual_checkpoint": int(row["budget"]),
        "rule_success_count": int(row["rule_success_count"]),
        "rule_success_rate": float(row["rule_success_rate"]),
        "sample_correct_count": int(row["sample_correct_count"]),
        "sample_accuracy": float(row["sample_accuracy"]),
        "remaining_rules": 29 - int(row["rule_success_count"]),
        "currently_incorrect_samples": 222 - int(row["sample_correct_count"]),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--per-task", type=Path, default=DEFAULT_TABLE)
    parser.add_argument("--scheme1", type=Path, default=DEFAULT_SCHEME1)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    rows = read_rows(args.per_task.resolve())
    curve = json.loads(args.scheme1.read_text(encoding="utf-8"))["data"]["autochecker"]
    tokens = sorted(row["first_tokens"] for row in rows)
    total = sum(tokens)

    bands = [
        ("≤10万", 0, 100_000),
        ("10万–50万", 100_000, 500_000),
        ("50万–100万", 500_000, 1_000_000),
        ("100万–500万", 1_000_000, 5_000_000),
        ("500万–1000万", 5_000_000, 10_000_000),
        ("1000万–2000万", 10_000_000, 20_000_000),
        (">2000万", 20_000_000, 10**18),
    ]
    distribution = []
    for label, lower, upper in bands:
        selected = [row for row in rows if lower < row["first_tokens"] <= upper]
        distribution.append({
            "band": label,
            "rule_count": len(selected),
            "rule_ids": [row["task_id"] for row in selected],
            "token_sum": sum(row["first_tokens"] for row in selected),
        })

    threshold_values = [
        100_000, 500_000, 1_000_000, 5_000_000, 7_011_769,
        10_000_000, 20_000_000, 20_078_433, 20_732_269,
    ]
    milestones = [milestone(curve, value) for value in threshold_values]
    top = rows[:4]
    summary = {
        "rule_count": len(rows),
        "sample_count": sum(row["sample_count"] for row in rows),
        "total_tokens": total,
        "minimum_tokens": min(tokens),
        "median_tokens": statistics.median(tokens),
        "mean_tokens": statistics.mean(tokens),
        "maximum_tokens": max(tokens),
        "mean_candidate_count": statistics.mean(row["first_round"] for row in rows),
        "median_candidate_count": statistics.median(row["first_round"] for row in rows),
        "maximum_candidate_count": max(row["first_round"] for row in rows),
        "top2_token_share": sum(row["first_tokens"] for row in rows[:2]) / total,
        "top3_token_share": sum(row["first_tokens"] for row in rows[:3]) / total,
        "top4_token_share": sum(row["first_tokens"] for row in rows[:4]) / total,
        "top4": top,
        "distribution": distribution,
        "milestones": milestones,
        "sample_metric_note": "Sample correctness uses the latest valid checker under each budget and can decrease when a later checker regresses.",
    }

    with (output / "autochecker_rule_distribution.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        fields = ["rank", "task_id", "sample_count", "first_round", "first_tokens", "token_share", "missing_token_calls", "imputed_tokens"]
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for rank, row in enumerate(rows, 1):
            writer.writerow({
                "rank": rank,
                "task_id": row["task_id"],
                "sample_count": row["sample_count"],
                "first_round": row["first_round"],
                "first_tokens": row["first_tokens"],
                "token_share": row["first_tokens"] / total,
                "missing_token_calls": row["missing_token_calls"],
                "imputed_tokens": row["imputed_tokens"],
            })
    (output / "autochecker_distribution.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    lines = [
        "# AutoChecker 最终规则与样本长尾分布",
        "",
        f"- 最终总 Token：{total:,}",
        f"- 单规则 Token：均值 {statistics.mean(tokens):,.0f}，中位数 {statistics.median(tokens):,.0f}，最大值 {max(tokens):,}",
        f"- 候选 Checker 数：均值 {statistics.mean(row['first_round'] for row in rows):.2f}，中位数 {statistics.median(row['first_round'] for row in rows):.0f}，最大值 {max(row['first_round'] for row in rows)}",
        f"- Token 集中度：前2条 {summary['top2_token_share']:.1%}，前3条 {summary['top3_token_share']:.1%}，前4条 {summary['top4_token_share']:.1%}",
        "",
        "## 最顽固规则",
        "",
        "| 规则 | 样本数 | 候选Checker数 | 首次全部正确Token | 占总Token |",
        "|---|---:|---:|---:|---:|",
    ]
    for row in top:
        lines.append(
            f"| {row['task_id']} | {row['sample_count']} | {row['first_round']} | "
            f"{row['first_tokens']:,} | {row['first_tokens'] / total:.1%} |"
        )
    lines.extend([
        "",
        "## 单规则 Token 分布",
        "",
        "| 区间 | 规则数 | Token合计 |",
        "|---|---:|---:|",
    ])
    for row in distribution:
        lines.append(f"| {row['band']} | {row['rule_count']} | {row['token_sum']:,} |")
    lines.extend([
        "",
        "## 不同单规则预算下的规则与样本状态",
        "",
        "| 预算上限 | 成功规则 | 正确样本 | 未成功规则 | 当前错误样本 |",
        "|---:|---:|---:|---:|---:|",
    ])
    for row in milestones:
        lines.append(
            f"| {row['budget']:,} | {row['rule_success_count']}/29 | "
            f"{row['sample_correct_count']}/222 | {row['remaining_rules']} | "
            f"{row['currently_incorrect_samples']} |"
        )
    lines.extend([
        "",
        "> 样本正确数采用预算内最后一个有效 Checker，因此后续 Checker 发生回退时，正确数可以下降。",
        "",
    ])
    (output / "autochecker_distribution.md").write_text("\n".join(lines), encoding="utf-8")
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
