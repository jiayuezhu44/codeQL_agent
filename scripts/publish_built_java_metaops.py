"""Publish the latest successful Java MetaOp queries as a Chroma manifest."""
import csv
import json
import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "output"
PREPARED = ROOT / "datasets/metaop_java_all/prepared"
TARGET = ROOT / "knowledge_base/java_metaops_built"


def native(path):
    path = Path(path).resolve()
    return Path("\\\\?\\" + str(path)) if os.name == "nt" else path


def main():
    eligible = {row["rule_id"] for row in csv.DictReader((PREPARED / "rules.csv").open(encoding="utf-8-sig"))}
    best = {}
    status_paths = []
    for batch in OUTPUT.iterdir():
        if not batch.is_dir() or not batch.name.startswith("metaop"):
            continue
        for directory, _, files in os.walk(batch, onerror=lambda _: None):
            if "run_status.json" in files:
                status_paths.append(Path(directory) / "run_status.json")
    for status_path in status_paths:
        try:
            status = json.loads(status_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        rule_id = status.get("rule_id")
        if rule_id not in eligible or not status.get("success"):
            continue
        query_name = Path(status.get("final_query") or "").name
        query = status_path.parent / "results" / query_name
        if not native(query).is_file():
            continue
        previous = best.get(rule_id)
        if previous is None or status_path.stat().st_mtime > previous[0]:
            best[rule_id] = (status_path.stat().st_mtime, status_path, query)
    missing = sorted(eligible - best.keys())
    manual_ids = {"java_metaop_435", "java_metaop_536", "java_metaop_537", "java_metaop_539"}
    if set(missing) != manual_ids:
        raise SystemExit(f"Only {len(best)}/{len(eligible)} successful MetaOps found; missing: " + ", ".join(missing))
    implementations = TARGET / "implementations"
    if TARGET.exists():
        shutil.rmtree(TARGET)
    implementations.mkdir(parents=True)
    manifest = []
    provenance = []
    for rule_id in sorted(eligible):
        manual = rule_id in manual_ids
        if manual:
            status_path = ROOT / "output/metaop_relation_review" / f"{rule_id.removeprefix('java_metaop_')}.ql"
            query = status_path
        else:
            _, status_path, query = best[rule_id]
        task = json.loads((PREPARED / rule_id / "task.json").read_text(encoding="utf-8"))
        target = implementations / f"{rule_id}.ql"
        shutil.copy2(native(query), target)
        manifest.append({
            "catalog_id": f"metaop:{rule_id}",
            "name": task.get("name") or task.get("description", "").splitlines()[0] or rule_id,
            "description": task.get("description") or task.get("original_english") or rule_id,
            "source_path": f"implementations/{rule_id}.ql",
            "artifact_type": "validated_ql_query",
            "meta_op_id": rule_id,
            "analysis_layer": task.get("analysis_layer", ""),
            "category": task.get("category", ""),
            "language": "java",
            "validation_claim": "manual_relation_review" if manual else "positive_and_negative_cases_passed",
        })
        provenance.append({"rule_id": rule_id, "status_file": None if manual else str(status_path.relative_to(ROOT)), "source_query": str(query.relative_to(ROOT)), "validation_claim": "manual_relation_review" if manual else "positive_and_negative_cases_passed"})
    (TARGET / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (TARGET / "provenance.json").write_text(json.dumps(provenance, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Published {len(manifest)} validated Java MetaOps to {TARGET}")


if __name__ == "__main__":
    main()
