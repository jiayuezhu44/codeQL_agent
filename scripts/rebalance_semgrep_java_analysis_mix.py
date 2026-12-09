"""Create a pinned Semgrep Java selection with a requested analysis mix.

The source dataset is never modified. The output contains a new selection,
copied source files, explicit classifications, and a replacement report.
"""
import argparse
import hashlib
import json
import shutil
from pathlib import Path


DATAFLOW_RULES = {
    "command-injection-process-builder",
    "servletresponse-writer-xss",
}

CFG_RULES = {
    "java-jwt-decode-without-verify",
    "cookie-missing-secure-flag",
    "insecure-smtp-connection",
}

REPLACEMENTS = {
    "use-of-default-aes": "cookie-missing-secure-flag",
    "des-is-deprecated": "insecure-smtp-connection",
}


def file_record(root: Path, relative: str, commit: str) -> dict:
    path = root / relative
    if not path.is_file():
        raise ValueError(f"Missing source file: {relative}")
    return {
        "path": relative,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "url": f"https://github.com/semgrep/semgrep-rules/blob/{commit}/{relative}",
    }


def classify(record: dict) -> tuple[str, str]:
    rule_id = record["rule_id"]
    if record.get("mode") == "taint" or rule_id in DATAFLOW_RULES:
        basis = "explicit Semgrep taint mode" if record.get("mode") == "taint" else "value/assignment/use relationship"
        return "DataFlow", basis
    if rule_id in CFG_RULES:
        return "CFG", "required safety/configuration step before sensitive operation"
    return "AST", "structural syntax/API pattern"


def rebalance(source: Path, output: Path) -> None:
    if output.exists():
        raise ValueError(f"Output exists: {output}")
    manifest = json.loads((source / "selection.json").read_text(encoding="utf-8"))
    candidates = json.loads((source / "candidates.json").read_text(encoding="utf-8"))
    by_id = {record["rule_id"]: record for record in candidates}
    records = []
    for original in manifest["records"]:
        replacement_id = REPLACEMENTS.get(original["rule_id"])
        record = dict(by_id[replacement_id]) if replacement_id else dict(original)
        relative_files = [record["rule_file"], *record.get("test_files", [])]
        record["files"] = [file_record(source / "all", name, manifest["commit"])
                           for name in dict.fromkeys(relative_files)]
        analysis_type, basis = classify(record)
        record["analysis_type"] = analysis_type
        record["classification_basis"] = basis
        records.append(record)

    counts = {kind: sum(record["analysis_type"] == kind for record in records)
              for kind in ("AST", "DataFlow", "CFG")}
    expected = {"AST": 16, "DataFlow": 11, "CFG": 3}
    if counts != expected or len(records) != 30 or len({r["rule_id"] for r in records}) != 30:
        raise ValueError(f"Unexpected composition: {counts}")

    output.mkdir(parents=True)
    shutil.copytree(source / "all", output / "all")
    (output / "selected").mkdir()
    for record in records:
        for entry in record["files"]:
            source_path = output / "all" / entry["path"]
            target_path = output / "selected" / entry["path"]
            target_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source_path, target_path)
    shutil.copy2(source / "candidates.json", output / "candidates.json")

    new_manifest = dict(manifest)
    new_manifest.update(
        records=records,
        selected_count=len(records),
        selection_scope="Minimal two-rule replacement to match Python 16 AST / 11 DataFlow / 3 CFG composition",
        analysis_mix=counts,
        parent_selection=str((source / "selection.json").resolve()),
    )
    (output / "selection.json").write_text(
        json.dumps(new_manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    report = {
        "source_dataset": str(source.resolve()),
        "target_mix": expected,
        "actual_mix": counts,
        "unchanged_rules": 28,
        "replacements": [{"old": old, "new": new} for old, new in REPLACEMENTS.items()],
        "dataflow_search_rules": sorted(DATAFLOW_RULES),
        "cfg_rules": sorted(CFG_RULES),
    }
    (output / "analysis_mix_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    rebalance(args.source.resolve(), args.output.resolve())
