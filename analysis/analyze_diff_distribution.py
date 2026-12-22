from __future__ import annotations

import csv
import json
import math
from pathlib import Path
from statistics import mean, median


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / "analysis" / "diff_distribution"


def percentile(values: list[int], probability: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    position = (len(ordered) - 1) * probability
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return float(ordered[lower])
    weight = position - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


def summarize(values: list[int]) -> dict[str, float | int]:
    return {
        "count": len(values),
        "min": min(values),
        "p25": percentile(values, 0.25),
        "median": median(values),
        "mean": mean(values),
        "p75": percentile(values, 0.75),
        "p90": percentile(values, 0.90),
        "p95": percentile(values, 0.95),
        "max": max(values),
        "total": sum(values),
    }


BINS = [
    ("0", 0, 0),
    ("1–9", 1, 9),
    ("10–19", 10, 19),
    ("20–49", 20, 49),
    ("50–99", 50, 99),
    ("100–199", 100, 199),
    ("200–499", 200, 499),
    ("500–999", 500, 999),
    ("1,000–2,499", 1000, 2499),
    ("2,500–4,999", 2500, 4999),
    ("5,000–9,999", 5000, 9999),
    ("10,000–24,999", 10000, 24999),
    ("25,000–49,999", 25000, 49999),
    ("≥50,000", 50000, None),
]


def histogram(values: list[int]) -> list[dict[str, int | str]]:
    rows = []
    for label, lower, upper in BINS:
        count = sum(1 for value in values if value >= lower and (upper is None or value <= upper))
        rows.append({"bin": label, "count": count})
    return rows


def main() -> None:
    projects: dict[str, dict[str, str]] = {}
    with (ROOT / "data" / "project_info.csv").open("r", encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            projects.setdefault(row["cve_id"], row)

    ids = [line.strip() for line in (ROOT / "cves_with_labels.txt").read_text(encoding="utf-8-sig").splitlines() if line.strip()]
    details: list[dict[str, int | str]] = []

    for cve_id in ids:
        project = projects[cve_id]
        cve_dir = ROOT / "cves" / cve_id
        repo_dir = cve_dir / project["github_repository_name"]
        diff_path = cve_dir / f"{cve_id}.diff"
        if not repo_dir.is_dir() or not diff_path.is_file():
            continue

        raw = diff_path.read_bytes()
        lines = raw.splitlines()
        additions = 0
        deletions = 0
        files_changed = 0
        binary_files = 0

        for raw_line in lines:
            line = raw_line.decode("utf-8", errors="replace")
            if line.startswith("diff --git "):
                files_changed += 1
            elif line.startswith("Binary files "):
                binary_files += 1
            elif line.startswith("+++") or line.startswith("---"):
                continue
            elif line.startswith("+"):
                additions += 1
            elif line.startswith("-"):
                deletions += 1

        details.append(
            {
                "cve_id": cve_id,
                "repository": project["github_repository_name"],
                "diff_total_lines": len(lines),
                "before_changed_lines": deletions,
                "after_changed_lines": additions,
                "changed_lines_total": additions + deletions,
                "net_line_change": additions - deletions,
                "files_changed": files_changed,
                "binary_files": binary_files,
                "diff_bytes": len(raw),
            }
        )

    if len(details) != 170:
        raise RuntimeError(f"Expected 170 complete CVEs, found {len(details)}")

    metrics = {
        "diff_total_lines": [int(row["diff_total_lines"]) for row in details],
        "before_changed_lines": [int(row["before_changed_lines"]) for row in details],
        "after_changed_lines": [int(row["after_changed_lines"]) for row in details],
        "changed_lines_total": [int(row["changed_lines_total"]) for row in details],
        "files_changed": [int(row["files_changed"]) for row in details],
    }
    summary = {name: summarize(values) for name, values in metrics.items()}
    histograms = {name: histogram(values) for name, values in metrics.items() if name in {
        "diff_total_lines", "before_changed_lines", "after_changed_lines"
    }}

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with (OUTPUT_DIR / "cve_diff_line_details.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(details[0].keys()))
        writer.writeheader()
        writer.writerows(details)
    (OUTPUT_DIR / "distribution_summary.json").write_text(
        json.dumps({"summary": summary, "histograms": histograms, "details": details}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(json.dumps({"sample_count": len(details), "summary": summary}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
