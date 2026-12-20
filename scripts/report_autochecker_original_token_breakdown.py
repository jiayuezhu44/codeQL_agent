#!/usr/bin/env python3
"""Build the original 29-rule AutoChecker input/cache/output token table."""

from __future__ import annotations

import argparse
import csv
import json
import statistics
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ROOT = ROOT / "output/token/first-success-all-20261204-151039-063732/python/autochecker_metaop"


def events(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--method-root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "output/token/autochecker-original-token-breakdown-20261215")
    args = parser.parse_args()

    rows = []
    for task_dir in sorted((p for p in args.method_root.iterdir() if p.is_dir()), key=lambda p: p.name):
        result = json.loads((task_dir / "result.json").read_text(encoding="utf-8"))
        calls = [x for x in events(task_dir / "events.jsonl") if x.get("event") == "usage"]
        input_tokens = sum(int(x.get("input_tokens") or 0) for x in calls)
        cached_tokens = sum(int(x.get("cached_input_tokens") or 0) for x in calls)
        output_tokens = sum(int(x.get("output_tokens") or 0) for x in calls)
        total_tokens = input_tokens + output_tokens
        rows.append({
            "rule_id": task_dir.name,
            "status": result.get("status"),
            "success": bool(result.get("success")),
            "usage_complete": bool(result.get("usage_complete")),
            "llm_calls": len(calls),
            "input_tokens": input_tokens,
            "cached_input_tokens": cached_tokens,
            "uncached_input_tokens": input_tokens - cached_tokens,
            "output_tokens": output_tokens,
            "total_tokens": total_tokens,
            "cache_share_of_input": cached_tokens / input_tokens if input_tokens else 0.0,
            "candidate_count": result.get("candidate_count"),
        })

    totals = [row["total_tokens"] for row in rows]
    summary = {
        "rule_count": len(rows),
        "success_count": sum(row["success"] for row in rows),
        "incomplete_usage_count": sum(not row["usage_complete"] for row in rows),
        "llm_calls": sum(row["llm_calls"] for row in rows),
        "input_tokens": sum(row["input_tokens"] for row in rows),
        "cached_input_tokens": sum(row["cached_input_tokens"] for row in rows),
        "uncached_input_tokens": sum(row["uncached_input_tokens"] for row in rows),
        "output_tokens": sum(row["output_tokens"] for row in rows),
        "total_tokens": sum(totals),
        "mean_total_tokens_per_rule": statistics.mean(totals),
        "median_total_tokens_per_rule": statistics.median(totals),
        "min_total_tokens": min(totals),
        "max_total_tokens": max(totals),
        "rules_below_100k": sum(value < 100_000 for value in totals),
        "rules_below_500k": sum(value < 500_000 for value in totals),
        "rules_at_least_1m": sum(value >= 1_000_000 for value in totals),
    }
    summary["cache_share_of_input"] = summary["cached_input_tokens"] / summary["input_tokens"]

    args.output_dir.mkdir(parents=True, exist_ok=True)
    fields = list(rows[0])
    with (args.output_dir / "per_rule_tokens.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    (args.output_dir / "per_rule_tokens.json").write_text(
        json.dumps({"source": str(args.method_root), "summary": summary, "rules": rows}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    md = [
        "# AutoChecker 原始29条规则 Token 明细",
        "",
        "统计口径：总 Token = 输入 Token + 输出 Token；缓存输入是输入 Token 的子集，不重复计入总 Token。",
        "",
        "| 规则 | 状态 | 完整记录 | LLM调用 | 输入 | 缓存输入 | 非缓存输入 | 输出 | 总Token |",
        "|---|---|:---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in rows:
        md.append(
            f"| {row['rule_id']} | {row['status']} | {'是' if row['usage_complete'] else '否'} | "
            f"{row['llm_calls']:,} | {row['input_tokens']:,} | {row['cached_input_tokens']:,} | "
            f"{row['uncached_input_tokens']:,} | {row['output_tokens']:,} | {row['total_tokens']:,} |"
        )
    md += [
        "",
        "## 汇总",
        "",
        f"- 规则数：{summary['rule_count']}",
        f"- 输入 Token：{summary['input_tokens']:,}",
        f"- 缓存输入 Token：{summary['cached_input_tokens']:,}",
        f"- 非缓存输入 Token：{summary['uncached_input_tokens']:,}",
        f"- 输出 Token：{summary['output_tokens']:,}",
        f"- 总 Token：{summary['total_tokens']:,}",
        f"- 每条规则平均：{summary['mean_total_tokens_per_rule']:,.2f}",
        f"- 每条规则中位数：{summary['median_total_tokens_per_rule']:,.0f}",
    ]
    (args.output_dir / "per_rule_tokens.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
