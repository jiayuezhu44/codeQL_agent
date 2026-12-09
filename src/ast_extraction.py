"""Extract CodeQL Python AST nodes for a single source file.

This is the streamlined, single-database extraction path. It outputs a flat
CSV of AST nodes and source locations (not a parent-child AST tree).
"""

import argparse
import asyncio
import csv
import json
import logging
import os
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from typing import Dict, List


QL_CODER_ROOT_DIR = str(Path(__file__).resolve().parents[1])
_CODEQL_DIR = Path(QL_CODER_ROOT_DIR) / "codeql_runtime" / "codeql"
CODEQL_PATH = os.environ.get(
    "CODEQL_PATH", str(_CODEQL_DIR / ("codeql.exe" if os.name == "nt" else "codeql"))
)


def resolve_single_source_file(task) -> Path:
    """Return the only Python source file configured for a rule task."""
    source_dir = Path(task.source_dir).resolve()
    if not source_dir.is_dir():
        raise ValueError(f"Source directory does not exist: {source_dir}")

    source_files = sorted(path for path in source_dir.rglob("*.py") if path.is_file())
    if len(source_files) != 1:
        raise ValueError(
            f"Expected exactly one Python file in {source_dir}, found {len(source_files)}"
        )
    return source_files[0]


def parse_codeql_csv_output(csv_content: str, logger=None) -> List[Dict]:
    """Parse the seven selected AST columns from CodeQL CSV output."""
    nodes = []
    logger = logger or logging.getLogger(__name__)
    if not csv_content.strip():
        return nodes

    reader = csv.reader(StringIO(csv_content))
    next(reader, None)  # BQRS CSV includes a header row.
    for row_number, row in enumerate(reader, start=2):
        if len(row) != 7:
            logger.warning(
                "Skipping AST CSV row %d: expected 7 columns, got %d",
                row_number, len(row),
            )
            continue
        try:
            nodes.append({
                "element": row[0],
                "node_type": row[1],
                "file_path": row[2].replace("\\", "/"),
                "start_line": int(row[3]),
                "end_line": int(row[4]),
                "start_column": int(row[5]),
                "end_column": int(row[6]),
            })
        except ValueError as exc:
            logger.warning("Skipping invalid AST CSV row %d: %s", row_number, exc)
    return nodes


def save_single_file_ast_nodes(nodes: List[Dict], output_path: str) -> None:
    """Save the normalized single-file AST schema to CSV."""
    fieldnames = [
        "element", "node_type", "file_path", "start_line", "end_line",
        "start_column", "end_column",
    ]
    with open(output_path, "w", encoding="utf-8", newline="") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(nodes)


async def run_codeql_query_with_bqrs(
    query_path: str,
    database_path: str,
    output_dir: str,
    logger,
    codeql_path: str = CODEQL_PATH,
) -> str:
    """Run a CodeQL query and decode its BQRS output to CSV."""
    bqrs_file = os.path.join(output_dir, f"results_{os.getpid()}.bqrs")
    cmd = [
        codeql_path, "query", "run",
        "--database", database_path,
        "--output", bqrs_file,
        query_path,
    ]
    logger.info("Running CodeQL query: %s", " ".join(cmd))
    process = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        cwd=QL_CODER_ROOT_DIR,
    )
    _, stderr = await process.communicate()
    if process.returncode != 0:
        raise RuntimeError(f"CodeQL query failed: {stderr.decode(errors='replace')}")

    decode_cmd = [codeql_path, "bqrs", "decode", "--format=csv", bqrs_file]
    logger.info("Converting BQRS to CSV...")
    try:
        process = await asyncio.create_subprocess_exec(
            *decode_cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=QL_CODER_ROOT_DIR,
        )
        stdout, stderr = await process.communicate()
        if process.returncode != 0:
            raise RuntimeError(f"BQRS decode failed: {stderr.decode(errors='replace')}")
        return stdout.decode("utf-8")
    finally:
        if os.path.exists(bqrs_file):
            os.remove(bqrs_file)


async def run_phase1(ql_agent, task, output_dir: str) -> Dict:
    """Extract CodeQL Python AST nodes from one source file and one database."""
    if getattr(task, "cases", None):
        try:
            from .java_autochecker import extract_ast
        except ImportError:
            from java_autochecker import extract_ast
        return await extract_ast(ql_agent, task, output_dir)
    try:
        rule_id = task.rule_id
        source_dir = Path(task.source_dir).resolve()
        source_file = resolve_single_source_file(task)
        database_path = Path(task.database_path).resolve()
        if not (database_path / "codeql-database.yml").is_file() or not (
            database_path / "db-python"
        ).is_dir():
            raise ValueError(f"Not a complete Python CodeQL database: {database_path}")

        relative_path = source_file.relative_to(source_dir).as_posix()
        ql_file_name = source_file.name.replace("\\", "\\\\").replace('"', '\\"')
        ql_agent.logger.info(
            "Starting single-file AST extraction: rule=%s, source=%s",
            rule_id, relative_path,
        )

        os.makedirs(output_dir, exist_ok=True)
        # The project-level qlpack is Java-only; use a local Python pack.
        qlpack_path = os.path.join(output_dir, "qlpack.yml")
        with open(qlpack_path, "w", encoding="utf-8") as qlpack_file:
            qlpack_file.write(
                "name: ql-coder/python-ast-extraction\n"
                "version: 0.0.0\n"
                "dependencies:\n"
                '  codeql/python-all: "*"\n'
            )

        query_path = os.path.join(output_dir, "print_ast_with_locations.ql")
        query = f'''/**
 * @name Python AST nodes for one source file
 * @description Extract Python AST nodes and source locations.
 * @kind table
 */

import python

from AstNode node, Location loc
where
  loc = node.getLocation() and
  loc.getFile().getBaseName() = "{ql_file_name}"
select node.toString(), node.getAQlClass(), loc.getFile().getRelativePath(),
  loc.getStartLine(), loc.getEndLine(), loc.getStartColumn(), loc.getEndColumn()
'''
        with open(query_path, "w", encoding="utf-8") as query_file:
            query_file.write(query)

        csv_content = await run_codeql_query_with_bqrs(
            query_path, str(database_path), output_dir, ql_agent.logger,
            getattr(task, "codeql_path", CODEQL_PATH),
        )
        nodes = parse_codeql_csv_output(csv_content, ql_agent.logger)
        nodes = [node for node in nodes if node["file_path"] == relative_path]
        if not nodes:
            raise ValueError(
                f"No AST nodes extracted for {relative_path}; "
                "check the source file, database, and query result paths"
            )

        ast_csv_path = os.path.join(output_dir, "ast_nodes.csv")
        save_single_file_ast_nodes(nodes, ast_csv_path)
        summary = f"""# AST Analysis for {rule_id}

Source file: {relative_path}
Database: {database_path}
Total AST nodes: {len(nodes)}

Output file: {ast_csv_path}
"""
        summary_path = os.path.join(output_dir, "phase1_output.txt")
        with open(summary_path, "w", encoding="utf-8") as summary_file:
            summary_file.write(summary)

        return {
            "success": True,
            "output": summary,
            "rule_id": rule_id,
            "source_file": str(source_file),
            "node_count": len(nodes),
            "output_files": {
                "ast_csv": ast_csv_path,
                "phase1_output": summary_path,
            },
            "phase": 1,
        }
    except Exception as exc:
        ql_agent.logger.error("Phase 1 failed: %s", exc)
        return {"success": False, "error": str(exc), "phase": 1}


def load_rule_task(task_path: Path, codeql_path: str = CODEQL_PATH):
    """Load task.json and resolve its relative directories."""
    task_path = task_path.resolve()
    data = json.loads(task_path.read_text(encoding="utf-8"))
    if data.get("schema_version") != 1 or data.get("language") != "python":
        raise ValueError("Expected schema_version=1 and language=python")
    task_root = task_path.parent
    return SimpleNamespace(
        rule_id=data["rule_id"],
        source_dir=str((task_root / data["source_dir"]).resolve()),
        database_path=str((task_root / data["database_dir"]).resolve()),
        codeql_path=codeql_path,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract one Python file's CodeQL AST")
    parser.add_argument("--task", required=True, type=Path, help="Path to task.json")
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--codeql", default=CODEQL_PATH)
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s - %(message)s")
    logger = logging.getLogger(__name__)
    try:
        task = load_rule_task(args.task, args.codeql)
        output_dir = (args.output_dir or args.task.resolve().parent / "ast_output").resolve()
        result = asyncio.run(
            run_phase1(SimpleNamespace(logger=logger), task, str(output_dir))
        )
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        logger.error("AST extraction failed: %s", exc)
        return 1

    if not result["success"]:
        return 1
    print(result["output"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
