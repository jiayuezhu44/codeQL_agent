"""Ingest MetaOps and build a searchable QL / MetaOp capability catalog.

Examples (run from project root):
  python scripts/build_knowledge_catalog.py
  python scripts/build_knowledge_catalog.py --metaop-manifest path/to/metaops.json

Manifest format (source_path is relative to the manifest):
  [{"catalog_id": "metaop:example", "name": "Example",
    "description": "User-authored capability description",
    "source_path": "example.ql"}]

``source_path`` may also point to a ``.txt`` reference fragment. Such entries
must describe their actual artifact type and validation status in the manifest;
they are indexed as reference knowledge, not presented as executable QL.

No model-generated descriptions or filename-to-Chroma-ID guesses are used.
"""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST_METADATA_FIELDS = (
    "artifact_type", "meta_op_id", "category", "implementation_role",
    "validation_claim", "language", "excel_row", "source_sha256",
)


DESCRIPTION_RE = re.compile(r"@description\s+(.+)", re.IGNORECASE)
SAFE_ID_RE = re.compile(r"^[A-Za-z0-9_.-]+$")


def read_jsonl(path: Path):
    records = []
    with path.open("r", encoding="utf-8") as source:
        for line_number, line in enumerate(source, 1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(f"Invalid JSON at {path}:{line_number}: {error}") from error
            if not isinstance(record, dict):
                raise ValueError(f"Expected an object at {path}:{line_number}")
            records.append(record)
    return records


def require_text(record, key, record_id):
    value = record.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{record_id}: missing nonempty field {key!r}")
    return value.strip()


def catalog_description(record, implementation: str) -> str:
    """Build a grounded capability description from fields in the source data."""
    operation = require_text(record, "meta_op", record["meta_op_id"])
    category = require_text(record, "category", record["meta_op_id"])
    match = DESCRIPTION_RE.search(implementation)
    ql_description = match.group(1).strip() if match else ""

    parts = [f"Capability: {operation}.", f"Category: {category}."]
    if ql_description and ql_description.rstrip(".") != operation.rstrip("。."):
        parts.append(f"Implementation description: {ql_description}")
    parts.append(
        "Implementation role: reference query, not a drop-in predicate. "
        "Validation status: not verified by a CodeQL rerun."
    )
    return " ".join(parts)


def convert(input_path: Path, source_report_path: Path, output_dir: Path):
    if output_dir.exists() and any(output_dir.iterdir()):
        raise ValueError("Conversion output directory must be empty; choose --metaop-output-dir to preserve reviewed implementations")
    records = read_jsonl(input_path)
    source_report = json.loads(source_report_path.read_text(encoding="utf-8"))
    expected_records = source_report.get("records")
    if expected_records is not None and expected_records != len(records):
        raise ValueError(
            f"Record count mismatch: report={expected_records}, jsonl={len(records)}"
        )

    implementations_dir = output_dir / "implementations"
    implementations_dir.mkdir(parents=True, exist_ok=True)

    manifest = []
    seen_ids = set()
    validation_counts = {}
    for record in records:
        meta_op_id = require_text(record, "meta_op_id", "unknown record")
        if meta_op_id in seen_ids:
            raise ValueError(f"Duplicate meta_op_id: {meta_op_id}")
        if not SAFE_ID_RE.fullmatch(meta_op_id):
            raise ValueError(f"Unsafe meta_op_id for filename: {meta_op_id}")
        seen_ids.add(meta_op_id)

        implementation = record.get("meta_impl")
        if not isinstance(implementation, str) or not implementation.strip():
            raise ValueError(f"{meta_op_id}: missing nonempty field 'meta_impl'")
        actual_sha256 = hashlib.sha256(implementation.encode("utf-8")).hexdigest()
        declared_sha256 = require_text(record, "query_sha256", meta_op_id)
        if actual_sha256 != declared_sha256:
            raise ValueError(f"{meta_op_id}: query_sha256 does not match meta_impl")

        validation = str(record.get("validation_claim") or "unknown")
        validation_counts[validation] = validation_counts.get(validation, 0) + 1
        source_path = implementations_dir / f"{meta_op_id}.ql"
        source_path.write_text(implementation, encoding="utf-8")

        manifest.append({
            "catalog_id": f"metaop:{meta_op_id}",
            "name": require_text(record, "meta_op", meta_op_id),
            "description": catalog_description(record, implementation),
            "source_path": source_path.relative_to(output_dir).as_posix(),
        })

    manifest_path = output_dir / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    conversion_report = {
        "schema_version": 1,
        "input": str(input_path.resolve()),
        "source_report": str(source_report_path.resolve()),
        "records": len(records),
        "manifest": str(manifest_path.resolve()),
        "implementations_dir": str(implementations_dir.resolve()),
        "validation_claims": validation_counts,
        "source_validation": source_report.get("validation", "unknown"),
    }
    report_path = output_dir / "conversion_report.json"
    report_path.write_text(
        json.dumps(conversion_report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return manifest_path, report_path, len(records)


def prepare_metaops(manifest_path, collection_name):
    manifest_path = Path(manifest_path).resolve()
    records = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(records, list) or not records:
        raise ValueError("MetaOp manifest must be a nonempty JSON array")
    prepared, seen = [], set()
    for record in records:
        for key in ("catalog_id", "name", "description", "source_path"):
            if not isinstance(record.get(key), str) or not record[key].strip():
                raise ValueError(f"Missing nonempty MetaOp field: {key}")
        catalog_id = record["catalog_id"]
        if catalog_id in seen:
            raise ValueError(f"Duplicate catalog_id: {catalog_id}")
        seen.add(catalog_id)
        path = (manifest_path.parent / record["source_path"]).resolve()
        if path.suffix.lower() not in (".ql", ".qll", ".txt"):
            raise ValueError(f"Expected .ql, .qll, or .txt source: {path}")
        raw = path.read_text(encoding="utf-8")
        if not raw.strip():
            raise ValueError(f"Empty source: {path}")
        document_id = "metaop_" + hashlib.sha256(catalog_id.encode()).hexdigest()
        metadata = {
            "catalog_id": catalog_id, "name": record["name"],
            "description": record["description"], "source_path": str(path),
            "collection_name": collection_name, "document_id": document_id,
            "type": "metaop", "language": record.get("language", "python"),
        }
        for key in MANIFEST_METADATA_FIELDS:
            value = record.get(key)
            if isinstance(value, (str, int, float, bool)) and value != "":
                metadata[key] = value
        # Hash the normalized source actually indexed; the manifest may predate edits.
        metadata["source_sha256"] = hashlib.sha256(raw.encode("utf-8")).hexdigest()
        text = f"# {record['name']}\n\n{record['description']}\n\n{raw}"
        prepared.append({"id": document_id, "raw_text": raw, "text": text,
                         "metadata": metadata, "collection": collection_name})
    return prepared


def catalog_documents(entries, catalog_collection_name):
    """Create one searchable Chroma document per catalog capability."""
    documents = []
    for entry in entries:
        catalog_id = entry["catalog_id"]
        document_id = "catalog_" + hashlib.sha256(catalog_id.encode()).hexdigest()
        name = entry.get("name") or catalog_id
        description = entry.get("description") or "No capability description supplied."
        source_collection = entry.get("collection_name") or ""
        source_document_id = entry.get("document_id") or ""
        source_path = entry.get("source_path") or ""
        text = (
            f"# {name}\n\n"
            f"Catalog ID: {catalog_id}\n"
            f"Kind: {entry['kind']}\n"
            f"Capability: {description}\n"
            f"Source collection: {source_collection}\n"
            f"Source document ID: {source_document_id}\n"
            f"Source path: {source_path}"
        )
        metadata = {
            "type": "catalog_entry",
            "catalog_id": catalog_id,
            "kind": entry["kind"],
            "name": entry.get("name") or "",
            "description": entry.get("description") or "",
            "collection_name": source_collection,
            "document_id": source_document_id,
            "source_path": source_path,
            "catalog_collection": catalog_collection_name,
        }
        for key in MANIFEST_METADATA_FIELDS:
            value = entry.get(key)
            if isinstance(value, (str, int, float, bool)) and value != "":
                metadata[key] = value
        documents.append({"id": document_id, "text": text, "metadata": metadata})
    return documents


def store_catalog(collection, documents, batch_size=100):
    expected_ids = {doc["id"] for doc in documents}
    existing_ids = set(collection.get(include=[])["ids"])
    stale_ids = sorted(existing_ids - expected_ids)
    for start in range(0, len(documents), batch_size):
        batch = documents[start:start + batch_size]
        collection.upsert(
            ids=[doc["id"] for doc in batch],
            documents=[doc["text"] for doc in batch],
            metadatas=[doc["metadata"] for doc in batch],
        )
    saved = collection.get(ids=[doc["id"] for doc in documents], include=[])
    if set(saved["ids"]) != expected_ids:
        raise RuntimeError("Catalog read-back verification failed")
    if stale_ids:
        collection.delete(ids=stale_ids)


def export_entries(collection, kind):
    entries, offset = [], 0
    where = {"type": "query" if kind == "ql" else "metaop"}
    while True:
        page = collection.get(where=where, limit=200, offset=offset,
                              include=["metadatas", "documents"])
        ids = page["ids"]
        if not ids:
            break
        for doc_id, metadata, document in zip(ids, page["metadatas"], page["documents"]):
            metadata = metadata or {}
            if not document or not document.strip():
                raise ValueError(f"Empty Chroma document: {collection.name}/{doc_id}")
            catalog_id = metadata.get("catalog_id") if kind == "metaop" else None
            catalog_id = catalog_id or f"{kind}:{collection.name}:{doc_id}"
            entry = {
                "catalog_id": catalog_id, "kind": kind,
                "name": metadata.get("name", ""),
                "description": metadata.get("description", ""),
                "collection_name": collection.name, "document_id": doc_id,
                "source_path": metadata.get("source_path") or metadata.get("file_path", ""),
            }
            for key in MANIFEST_METADATA_FIELDS:
                value = metadata.get(key)
                if isinstance(value, (str, int, float, bool)) and value != "":
                    entry[key] = value
            entries.append(entry)
        offset += len(ids)
    return entries


def build(client, args):
    if len({args.ql_collection, args.metaop_collection, args.catalog_collection}) != 3:
        raise ValueError("QL, MetaOp and catalog collection names must all differ")
    # Preflight existing QL data and all manifest files before writing MetaOps.
    entries = export_entries(client.get_collection(args.ql_collection), "ql")
    if not entries:
        raise ValueError("No type=query documents in the QL collection")
    prepared = (prepare_metaops(args.metaop_manifest, args.metaop_collection)
                if args.metaop_manifest else [])
    if prepared:
        collection = client.get_or_create_collection(args.metaop_collection)
        archive = Path(args.output_dir) / "metaop_raw" / args.metaop_collection
        archive.mkdir(parents=True, exist_ok=True)
        for doc in prepared:
            (archive / (doc["id"] + ".json")).write_text(
                json.dumps({"schema_version": 1, **doc}, ensure_ascii=False, indent=2),
                encoding="utf-8")
            collection.upsert(ids=[doc["id"]], documents=[doc["text"]],
                              metadatas=[doc["metadata"]])
            saved = collection.get(ids=[doc["id"]], include=["documents", "metadatas"])
            if (saved["ids"] != [doc["id"]] or saved["documents"] != [doc["text"]]
                    or saved["metadatas"] != [doc["metadata"]]):
                raise RuntimeError(f"MetaOp read-back verification failed: {doc['id']}")
    if prepared or args.include_metaops:
        entries.extend(export_entries(client.get_collection(args.metaop_collection), "metaop"))
    catalog_ids = [entry["catalog_id"] for entry in entries]
    if len(set(catalog_ids)) != len(catalog_ids):
        raise ValueError("Duplicate catalog IDs across exported entries")
    entries.sort(key=lambda entry: entry["catalog_id"])
    output = Path(args.output_dir)
    output.mkdir(parents=True, exist_ok=True)
    payload = {"schema_version": 1, "entries": entries}
    destination = output / "ql_metaop_catalog.json"
    temporary = output / "ql_metaop_catalog.json.tmp"
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(destination)
    catalog_docs = catalog_documents(entries, args.catalog_collection)
    catalog_collection = client.get_or_create_collection(args.catalog_collection)
    store_catalog(catalog_collection, catalog_docs)
    incomplete = sum(not e["name"] or not e["description"] for e in entries)
    print(f"Catalog: {destination} ({len(entries)} entries)")
    print(f"Catalog Chroma collection: {args.catalog_collection} ({len(catalog_docs)} entries)")
    print(f"Entries needing name/description review: {incomplete}")
    return payload


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare-only", action="store_true", help="Convert raw MetaOps without accessing Chroma")
    parser.add_argument("--input", type=Path, default=ROOT / "meta_api_db.jsonl")
    parser.add_argument("--report", type=Path, default=ROOT / "report.json")
    parser.add_argument("--metaop-output-dir", type=Path, default=ROOT / "knowledge_base" / "metaops")
    parser.add_argument("--ql-collection", default="codeql_local_queries")
    parser.add_argument("--metaop-collection", default="codeql_python_metaops")
    parser.add_argument("--catalog-collection", default="codeql_ql_metaop_catalog")
    parser.add_argument("--metaop-manifest", type=Path)
    parser.add_argument("--dry-run", action="store_true",
                        help="Validate manifest and sources offline without writes or Chroma")
    parser.add_argument("--include-metaops", action="store_true",
                        help="Also export an already existing MetaOp collection")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "knowledge_base" / "catalog")
    args = parser.parse_args()
    if args.prepare_only and (args.dry_run or args.metaop_manifest or args.include_metaops):
        parser.error("--prepare-only cannot be combined with --dry-run, --metaop-manifest or --include-metaops")
    try:
        if args.prepare_only:
            manifest_path, report_path, count = convert(args.input, args.report, args.metaop_output_dir)
            print(f"MetaOps prepared: {count}\nManifest: {manifest_path}\nConversion report: {report_path}")
            return
        if args.dry_run:
            if not args.metaop_manifest:
                raise ValueError("--dry-run requires --metaop-manifest")
            prepared = prepare_metaops(args.metaop_manifest, args.metaop_collection)
            records = json.loads(args.metaop_manifest.read_text(encoding="utf-8"))
            changed = sum(bool(r.get("source_sha256")) and
                          r["source_sha256"] != d["metadata"]["source_sha256"]
                          for r, d in zip(records, prepared))
            print(f"Validated MetaOps: {len(prepared)}")
            print(f"Stale manifest hashes: {changed}; import uses current source hashes")
            print("Offline validation only: Chroma and QL collection not checked; no writes")
            return
        sys.path.insert(0, str(ROOT / "src"))
        from config import get_chroma_client
        build(get_chroma_client(), args)
    except Exception as error:
        parser.exit(1, f"Catalog build failed: {error}\n")


if __name__ == "__main__":
    main()
