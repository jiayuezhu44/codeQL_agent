"""Merge AutoChecker reruns into their base batches and report final metrics."""

import argparse
import csv
import json
import re
from pathlib import Path

from summarize_autochecker_results import filesystem_path, load_json, find_results_dir


EVALUATION_RE = re.compile(r"(?m)^- (TP|FP|FN|TN): ([0-9]+)\s*$")
ITERATION_RE = re.compile(r"feedback_iter_([0-9]+)\.txt$")


def merge_entries(base, rerun):
    selected = {entry["rule_id"]: (base, entry) for entry in load_json(base / "summary.json")}
    for entry in load_json(rerun / "summary.json"):
        selected[entry["rule_id"]] = (rerun, entry)
    return list(selected.values())


def latest_evaluation(results_dir):
    candidates = []
    for path in results_dir.glob("feedback_iter_*.txt"):
        match = ITERATION_RE.search(path.name)
        if match:
            candidates.append((int(match.group(1)), path))
    for iteration, path in sorted(candidates, reverse=True):
        values = {
            key: int(value)
            for key, value in EVALUATION_RE.findall(
                filesystem_path(path).read_text(encoding="utf-8", errors="replace")
            )
        }
        if all(key in values for key in ("TP", "FP", "FN", "TN")):
            return iteration, values
    return None, None


def summarize(entries, prepared_dir):
    totals = {key: 0 for key in ("TP", "FP", "FN", "TN")}
    compile_success = compile_failure = retry_iterations = compile_mcp_calls = 0
    tokens = []
    durations = []
    fallbacks = []
    missing = []
    expected_samples = 0

    for batch, entry in entries:
        task = load_json(prepared_dir / entry["rule_id"] / "task.json")
        expected_samples += len(task.get("cases", []))
        status = entry.get("status", {})
        iterations = int(status.get("total_iterations") or 0)
        retry_iterations += max(iterations - 1, 0)
        results_dir = find_results_dir(batch, entry)
        if results_dir is None:
            missing.append(entry["rule_id"])
            continue

        evaluation_iteration, evaluation = latest_evaluation(results_dir)
        if evaluation is None:
            missing.append(entry["rule_id"])
        else:
            for key in totals:
                totals[key] += evaluation[key]
            if evaluation_iteration != iterations:
                fallbacks.append({
                    "rule_id": entry["rule_id"],
                    "run_iterations": iterations,
                    "evaluation_iteration": evaluation_iteration,
                })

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
            token_count = usage.get("total_effective_tokens")
            duration = analysis.get("duration_seconds")
            if isinstance(token_count, (int, float)):
                tokens.append(int(token_count))
            if isinstance(duration, (int, float)):
                durations.append(float(duration))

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
                if (event.get("type") == "item.completed"
                        and item.get("type") == "mcp_tool_call"
                        and item.get("server") == "codeql_compile"):
                    compile_mcp_calls += 1

    correct = totals["TP"] + totals["TN"]
    samples = sum(totals.values())
    successful = sum(bool(entry.get("status", {}).get("success")) for _, entry in entries)
    return {
        "rules_successful": successful,
        "rules_total": len(entries),
        "compile_success": compile_success,
        "compile_failure": compile_failure,
        "sample_correct": correct,
        "sample_total": expected_samples,
        "sample_evaluated": samples,
        "confusion_matrix": totals,
        "compile_mcp_calls_per_retry": (
            compile_mcp_calls / retry_iterations if retry_iterations else None
        ),
        "tokens_average": sum(tokens) / len(tokens) if tokens else None,
        "tokens_maximum": max(tokens) if tokens else None,
        "duration_average_seconds": sum(durations) / len(durations) if durations else None,
        "duration_maximum_seconds": max(durations) if durations else None,
        "fallback_evaluations": fallbacks,
        "missing_evaluations": missing,
    }


def pct(numerator, denominator):
    return 100 * numerator / denominator if denominator else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("base_no_metaop", "rerun_no_metaop", "base_metaop", "rerun_metaop"):
        parser.add_argument("--" + name.replace("_", "-"), type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument(
        "--prepared-dir", type=Path,
        default=Path("datasets/autochecker_pmd_java/prepared"),
    )
    args = parser.parse_args()

    groups = {
        "rag_atomic_no_metaop_mcp": summarize(merge_entries(
            args.base_no_metaop.resolve(), args.rerun_no_metaop.resolve()),
            args.prepared_dir.resolve()),
        "rag_atomic_mcp": summarize(merge_entries(
            args.base_metaop.resolve(), args.rerun_metaop.resolve()),
            args.prepared_dir.resolve()),
    }
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    (output / "completed_summary.json").write_text(
        json.dumps(groups, ensure_ascii=False, indent=2), encoding="utf-8")

    rows = []
    for name, data in groups.items():
        rows.append({
            "mode": name,
            "rule_success_rate": f"{data['rules_successful']}/{data['rules_total']} = {pct(data['rules_successful'], data['rules_total']):.1f}%",
            "compile_pass_fail": f"{data['compile_success']} / {data['compile_failure']}",
            "sample_accuracy": f"{data['sample_correct']}/{data['sample_total']} = {pct(data['sample_correct'], data['sample_total']):.1f}%",
            "evaluated_sample_accuracy": f"{data['sample_correct']}/{data['sample_evaluated']} = {pct(data['sample_correct'], data['sample_evaluated']):.1f}%",
            "compile_calls_per_retry": f"{data['compile_mcp_calls_per_retry'] or 0:.2f} 次",
            "tokens_average_maximum": f"{data['tokens_average']/10000:.2f} 万 / {data['tokens_maximum']/10000:.2f} 万",
            "duration_average_maximum": f"{data['duration_average_seconds']/60:.2f} 分钟 / {data['duration_maximum_seconds']/60:.2f} 分钟",
            "model": "gpt-5.6-luna",
        })
    with (output / "completed_summary.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(json.dumps(rows, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
