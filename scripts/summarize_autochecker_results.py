"""Build a comparison table from Java AutoChecker experiment batches."""

import argparse
import csv
import json
import re
from pathlib import Path


EVALUATION_RE = re.compile(r"(?m)^- (TP|FP|FN|TN): ([0-9]+)\s*$")


def filesystem_path(path):
    path = Path(path)
    text = str(path)
    prefix = chr(92) * 2 + "?" + chr(92)
    if path.is_absolute() and len(text) >= 240 and not text.startswith(prefix):
        return Path(prefix + text)
    return path


def load_json(path):
    return json.loads(filesystem_path(path).read_text(encoding="utf-8-sig"))


def find_results_dir(batch, entry):
    container_output = entry.get("status", {}).get("output_dir") or ""
    marker = "/app/output/"
    if marker in container_output:
        relative = Path(container_output.split(marker, 1)[1])
        mapped = filesystem_path(batch / relative)
        if mapped.is_dir():
            return mapped
        if batch.name == "results" and relative.parts[:1] == ("results",):
            mapped = filesystem_path(batch / Path(*relative.parts[1:]))
            if mapped.is_dir():
                return mapped
    direct = batch / entry["rule_id"] / entry["mode"]
    candidates = list(direct.glob("*/results")) if direct.is_dir() else []
    if not candidates:
        return None
    if len(candidates) != 1:
        raise ValueError(
            f"Expected one results directory for {entry['rule_id']} / "
            f"{entry['mode']} in {batch}, found {len(candidates)}"
        )
    return candidates[0]


def final_evaluation(results_dir, iterations):
    evaluation_path = results_dir / f"evaluation_iter_{iterations}.json"
    if not evaluation_path.is_file():
        candidates = sorted(
            results_dir.glob("evaluation_iter_*.json"),
            key=lambda path: int(re.search(r"([0-9]+)$", path.stem).group(1)),
        )
        if candidates:
            evaluation_path = candidates[-1]
    if evaluation_path.is_file():
        payload = load_json(evaluation_path)
        evaluation = payload.get("evaluation", payload)
        values = {
            key: evaluation.get(key.lower())
            for key in ("TP", "FP", "FN", "TN")
        }
        if all(isinstance(value, int) for value in values.values()):
            return values
    feedback = results_dir / f"feedback_iter_{iterations}.txt"
    if not feedback.is_file():
        return None
    values = {
        key: int(value)
        for key, value in EVALUATION_RE.findall(
            filesystem_path(feedback).read_text(encoding="utf-8", errors="replace")
        )
    }
    return values if all(key in values for key in ("TP", "FP", "FN", "TN")) else None


def summarize_group(batch, entries):
    totals = {key: 0 for key in ("TP", "FP", "FN", "TN")}
    compile_success = 0
    compile_failure = 0
    tokens = []
    durations = []
    compile_mcp_calls = 0
    retry_iterations = 0
    missing_evaluations = []

    for entry in entries:
        status = entry.get("status", {})
        results_dir = find_results_dir(batch, entry)
        iterations = int(status.get("total_iterations") or 0)
        retry_iterations += max(iterations - 1, 0)
        if results_dir is None:
            missing_evaluations.append(entry["rule_id"])
            continue
        evaluation = final_evaluation(results_dir, iterations)
        if evaluation is None:
            missing_evaluations.append(entry["rule_id"])
        else:
            for key in totals:
                totals[key] += evaluation[key]

        for compilation in results_dir.glob("compilation_iter_*.txt"):
            text = filesystem_path(compilation).read_text(
                encoding="utf-8", errors="replace"
            )
            if "COMPILATION SUCCESS" in text:
                compile_success += 1
            else:
                compile_failure += 1

        metadata_path = results_dir / "iterative_metadata.json"
        if metadata_path.is_file():
            metadata = load_json(metadata_path)
            analysis = metadata.get("analysis_metadata", metadata)
            usage = analysis.get("api_usage_summary", {})
            duration = analysis.get("duration_seconds")
            token_count = usage.get("total_effective_tokens")
            if isinstance(duration, (int, float)):
                durations.append(float(duration))
            if isinstance(token_count, (int, float)):
                tokens.append(int(token_count))

        for output in results_dir.glob("phase3_iter_*_output.txt"):
            match = re.search(r"phase3_iter_([0-9]+)_output", output.name)
            if not match or int(match.group(1)) < 2:
                continue
            for line in filesystem_path(output).read_text(
                encoding="utf-8", errors="replace"
            ).splitlines():
                try:
                    event = json.loads(line)
                except ValueError:
                    continue
                item = event.get("item", {})
                if (
                    event.get("type") == "item.completed"
                    and item.get("type") == "mcp_tool_call"
                    and item.get("server") == "codeql_compile"
                ):
                    compile_mcp_calls += 1

    correct = totals["TP"] + totals["TN"]
    samples = sum(totals.values())
    successful = sum(bool(entry.get("status", {}).get("success")) for entry in entries)
    return {
        "rules_successful": successful,
        "rules_total": len(entries),
        "sample_correct": correct,
        "sample_total": samples,
        "confusion_matrix": totals,
        "compile_success": compile_success,
        "compile_failure": compile_failure,
        "retry_iterations": retry_iterations,
        "compile_mcp_calls": compile_mcp_calls,
        "compile_mcp_calls_per_retry": (
            compile_mcp_calls / retry_iterations if retry_iterations else None
        ),
        "tokens_average": sum(tokens) / len(tokens) if tokens else None,
        "tokens_maximum": max(tokens) if tokens else None,
        "duration_average_seconds": sum(durations) / len(durations) if durations else None,
        "duration_maximum_seconds": max(durations) if durations else None,
        "rules_with_token_data": len(tokens),
        "rules_with_duration_data": len(durations),
        "missing_final_evaluations": missing_evaluations,
    }


def percent(numerator, denominator):
    return 100.0 * numerator / denominator if denominator else 0.0


def format_number(value, divisor=1.0, suffix=""):
    if value is None:
        return "N/A"
    return f"{value / divisor:.2f}{suffix}"


def display_rows(groups):
    rows = []
    rows.append(("规则检测成功率", {
        name: f"{data['rules_successful']}/{data['rules_total']} = "
              f"{percent(data['rules_successful'], data['rules_total']):.1f}%"
        for name, data in groups.items()
    }))
    rows.append(("外层编译通过 / 失败轮数", {
        name: f"{data['compile_success']} / {data['compile_failure']}"
        for name, data in groups.items()
    }))
    rows.append(("样本正确率", {
        name: f"{data['sample_correct']}/{data['sample_total']} = "
              f"{percent(data['sample_correct'], data['sample_total']):.1f}%"
        for name, data in groups.items()
    }))
    rows.append(("单次 retry 平均 compile 调用次数", {
        name: format_number(data["compile_mcp_calls_per_retry"], suffix=" 次")
        for name, data in groups.items()
    }))
    rows.append(("每规则 token 平均 / 最大", {
        name: f"{format_number(data['tokens_average'], 10000, ' 万')} / "
              f"{format_number(data['tokens_maximum'], 10000, ' 万')}"
        for name, data in groups.items()
    }))
    rows.append(("每规则耗时平均 / 最大", {
        name: f"{format_number(data['duration_average_seconds'], 60, ' 分钟')} / "
              f"{format_number(data['duration_maximum_seconds'], 60, ' 分钟')}"
        for name, data in groups.items()
    }))
    return rows


def write_reports(groups, output_dir):
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "autochecker_summary.json").write_text(
        json.dumps(groups, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    rows = display_rows(groups)
    names = list(groups)
    with (output_dir / "autochecker_summary.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as handle:
        writer = csv.writer(handle)
        writer.writerow(["指标", *names])
        for label, values in rows:
            writer.writerow([label, *(values[name] for name in names)])

    markdown = ["| 指标 | " + " | ".join(names) + " |"]
    markdown.append("|---|" + "---:|" * len(names))
    for label, values in rows:
        markdown.append(
            "| " + label + " | " + " | ".join(values[name] for name in names) + " |"
        )
    markdown.append("")
    markdown.append(
        "口径：样本正确率 = Σ(TP+TN) / Σ(TP+FP+FN+TN)；"
        "编译轮数统计每轮工作流生成查询后的外层 CodeQL 编译结果。"
    )
    (output_dir / "autochecker_summary.md").write_text(
        "\n".join(markdown) + "\n", encoding="utf-8"
    )
    print("\n".join(markdown))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--batches", type=Path, nargs="+", required=True,
        help="Directories containing summary.json",
    )
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()

    groups = {}
    for raw_batch in args.batches:
        batch = raw_batch.resolve()
        summary_path = batch / "summary.json"
        if not summary_path.is_file():
            parser.error(f"Missing summary.json: {summary_path}")
        entries = load_json(summary_path)
        for mode in dict.fromkeys(entry["mode"] for entry in entries):
            selected = [entry for entry in entries if entry["mode"] == mode]
            name = mode
            if name in groups:
                name = f"{batch.parent.name}/{mode}"
            groups[name] = summarize_group(batch, selected)

    write_reports(groups, args.output_dir.resolve())


if __name__ == "__main__":
    main()
