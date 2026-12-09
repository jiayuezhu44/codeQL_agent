"""Prepare the 17 selected AutoChecker cases that override PMD properties."""

import argparse
import csv
import json
import re
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATASET = ROOT / "datasets/autochecker_pmd_java"
DEFAULT_OUTPUT = ROOT / "datasets/autochecker_property17/prepared"
TARGET_RULES = {
    "codestyle/MethodNamingConventions", "design/SignatureDeclareThrowsException",
    "errorprone/AvoidDuplicateLiterals", "errorprone/AvoidUsingOctalValues",
}

def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

def properties(test_xml):
    xml = ET.fromstring(test_xml)
    return tuple((node.attrib["name"], (node.text or "").strip()) for node in xml.iter()
                 if node.tag.split("}")[-1] == "rule-property")

def java_filename(code):
    match = re.search(r"public\s+(?:(?:abstract|final|sealed|strictfp)\s+)*"
                      r"(?:class|interface|enum|record|@interface)\s+(\w+)", code)
    return (match.group(1) if match else "TestCase") + ".java"

def prepare(dataset, output):
    if output.exists():
        raise ValueError(f"Output already exists: {output}")
    rules = {row["rule_id"]: row for row in map(json.loads,
             (dataset / "rules.jsonl").read_text(encoding="utf-8").splitlines())}
    grouped = defaultdict(list)
    for case in map(json.loads, (dataset / "cases.jsonl").read_text(encoding="utf-8").splitlines()):
        props = properties(case["test_xml"])
        if case["rule_id"] in TARGET_RULES and props:
            grouped[(case["rule_id"], props)].append(case)
    count = sum(map(len, grouped.values()))
    if count != 17 or len(grouped) != 14:
        raise ValueError(f"Expected 17 cases in 14 configurations, found {count} in {len(grouped)}")
    output.mkdir(parents=True)
    rows, manifest, indices = [], [], defaultdict(int)
    for (original, props), cases in sorted(grouped.items()):
        indices[original] += 1
        rule_id = f"{original.replace('/', '__')}__configured_{indices[original]:02d}"
        root = output / rule_id
        root.mkdir()
        records = []
        for case in cases:
            case_id = case["test_id"].rsplit("/", 1)[-1].zfill(4)
            folder, prop_dict = root / "cases" / case_id, dict(props)
            source = folder / "source"
            source.mkdir(parents=True)
            filename = java_filename(case["code"])
            (source / filename).write_text(case["code"], encoding="utf-8")
            label = int(case["expected_problems"] > 0)
            sample = {"sample_id": case["test_id"], "rule_id": rule_id, "file_path": filename,
                      "label": label, "start_line": 1, "anchor_line": 1,
                      "end_line": max(1, len(case["code"].splitlines()))}
            save(folder / "annotations.json", {"schema_version": 1, "rule_id": rule_id, "samples": [sample]})
            save(folder / "task.json", {"schema_version": 1, "language": "java", "rule_id": rule_id,
                 "source_dir": "source", "database_dir": "database",
                 "annotations_file": "annotations.json", "rule_properties": prop_dict})
            records.append({"case_id": case_id, "original_test_id": case["test_id"],
                "source_dir": f"cases/{case_id}/source", "database_dir": f"cases/{case_id}/database",
                "annotations_file": f"cases/{case_id}/annotations.json", "label": label,
                "rule_properties": prop_dict})
        prop_text = ", ".join(f"{name}={value}" for name, value in props)
        task = {"schema_version": 1, "language": "java", "rule_id": rule_id,
            "original_rule_id": original, "rule_properties": dict(props),
            "description": rules[original]["description"] +
                "\nEffective test configuration (overrides defaults): " + prop_text +
                ". Apply this exact configuration to every case in this task.",
            "cases": records, "source_dir": records[0]["source_dir"],
            "database_dir": records[0]["database_dir"], "annotations_file": records[0]["annotations_file"],
            "catalog_collection": "codeql_java_ql_catalog", "guides_collection": "codeql_java_guides",
            "python_stdlib_collection": "codeql_java_stdlib", "local_queries_collection": "codeql_java_queries",
            "qll_collection": "codeql_java_libraries"}
        save(root / "task.json", task)
        rows.append({"rule_id": rule_id})
        manifest.append({"rule_id": rule_id, "original_rule_id": original,
                         "rule_properties": dict(props), "cases": [c["test_id"] for c in cases]})
    with (output / "rules.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["rule_id"]); writer.writeheader(); writer.writerows(rows)
    save(output / "preparation_report.json", {"configuration_tasks": len(rows), "cases": count,
         "logical_rules": len(TARGET_RULES), "manifest": manifest})
    print(f"Prepared {count} cases in {len(rows)} fixed-configuration tasks")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args(); prepare(args.dataset, args.output)
