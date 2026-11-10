#!/usr/bin/env python3
"""Build one Python CodeQL database per prepared task (no commit checkout)."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import subprocess

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PREPARED = PROJECT_ROOT / "datasets/ha_pilot_5/prepared"


def source_digest(source):
    digest = hashlib.sha256()
    for path in sorted(p for p in source.rglob("*") if p.is_file()):
        digest.update(path.relative_to(source).as_posix().encode())
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def database_complete(database):
    metadata = database / "codeql-database.yml"
    if not metadata.is_file() or not (database / "db-python").is_dir():
        return False
    data = yaml.safe_load(metadata.read_text(encoding="utf-8")) or {}
    return data.get("finalised") is True


def process_task(task_path, codeql, overwrite=False, dry_run=False):
    try:
        task_path = task_path.resolve()
        task = json.loads(task_path.read_text(encoding="utf-8"))
        if task.get("schema_version") != 1 or task.get("language") != "python":
            raise ValueError("Expected schema_version=1 and language=python")
        root = task_path.parent
        source = (root / task["source_dir"]).resolve()
        database = (root / task["database_dir"]).resolve()
        if not source.is_relative_to(root) or not database.is_relative_to(root):
            raise ValueError("Source and database must be inside the task directory")
        if source == root or database == root or source.is_relative_to(database) or database.is_relative_to(source):
            raise ValueError("Source and database must be separate subdirectories")
        if not source.is_dir() or not any(source.rglob("*.py")):
            raise ValueError(f"No Python source found: {source}")
        digest = source_digest(source)
        stamp = root / "database_build.json"
        if database.exists() and not overwrite:
            previous = json.loads(stamp.read_text(encoding="utf-8")) if stamp.exists() else {}
            if database_complete(database) and previous.get("source_sha256") == digest:
                return "skipped", f"{task['rule_id']}: completed database exists"
            raise ValueError("Database is incomplete or source changed; use --overwrite")
        command = [codeql, "database", "create", str(database),
                   "--source-root", str(source), "--language", "python",
                   "--build-mode=none"]
        if overwrite:
            command.append("--overwrite")
        if dry_run:
            return "dry_run", subprocess.list2cmdline(command)
        log_path = root / "database_build.log"
        with log_path.open("w", encoding="utf-8") as log:
            log.write(subprocess.list2cmdline(command) + "\n")
            log.flush()
            result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, timeout=600)
        if result.returncode != 0 or not database_complete(database):
            raise ValueError(f"Build failed or database not finalised; see {log_path}")
        if source_digest(source) != digest:
            raise ValueError("Source changed during build; rebuild required")
        stamp.write_text(json.dumps({"rule_id": task["rule_id"],
                                    "source_sha256": digest}, indent=2) + "\n", encoding="utf-8")
        return "success", f"{task['rule_id']}: {database}"
    except (OSError, ValueError, KeyError, yaml.YAMLError, subprocess.SubprocessError) as exc:
        return "failed", f"{task_path}: {exc}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--task", type=Path, help="Path to one task.json")
    group.add_argument("--prepared-dir", type=Path, default=DEFAULT_PREPARED)
    default_cli = PROJECT_ROOT / "codeql_runtime/codeql" / ("codeql.exe" if os.name == "nt" else "codeql")
    parser.add_argument("--codeql", default=os.environ.get("CODEQL_PATH") or str(default_cli))
    parser.add_argument("--overwrite", action="store_true", help="Rebuild an existing task database")
    parser.add_argument("--dry-run", action="store_true", help="Validate tasks and print commands only")
    parser.add_argument("--parallel", action="store_true")
    parser.add_argument("--max-workers", type=int, default=4)
    args = parser.parse_args()
    if args.max_workers < 1:
        parser.error("--max-workers must be positive")
    tasks = [args.task] if args.task else sorted(args.prepared_dir.glob("*/task.json"))
    if not tasks:
        print(f"No tasks found: {args.prepared_dir}")
        return 1
    def run(path):
        return process_task(path, args.codeql, args.overwrite, args.dry_run)
    if args.parallel:
        with ThreadPoolExecutor(max_workers=args.max_workers) as executor:
            results = list(executor.map(run, tasks))
    else:
        results = [run(path) for path in tasks]
    for status, message in results:
        print(f"[{status}] {message}")
    counts = {status: sum(s == status for s, _ in results)
              for status in ("success", "skipped", "dry_run", "failed")}
    print(f"Tasks: {len(tasks)}; {counts}")
    return int(counts["failed"] > 0)


if __name__ == "__main__":
    raise SystemExit(main())
