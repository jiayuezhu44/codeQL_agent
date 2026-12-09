"""Diff/AST and paired-database adapter using the local QLCoder checkout.

QLCoder's CSV parser, AST document formatter and QueryEvaluator are imported
unchanged. Diff coordinates are kept separate for the two revisions.
"""
import asyncio
import hashlib
import importlib
import json
import re
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

from .config import CODEQL_PATH, get_chroma_client

AST_COLLECTION = "cve_ast_cache_QLCoder"


def load_source(root):
    """Load QLCoder under a separate package name, without shadowing our src."""
    root = Path(root).resolve()
    name = "_source_QLCoder_" + hashlib.sha256(str(root).encode()).hexdigest()[:12]
    if name not in sys.modules:
        package = ModuleType(name)
        package.__path__ = [str(root / "src")]
        sys.modules[name] = package
    return SimpleNamespace(
        ast=importlib.import_module(name + ".ast_extraction"),
        evaluation=importlib.import_module(name + ".evaluation"),
    )


def make_task(root, cve_id, output_dir, model, max_iteration):
    """Map an existing CVE diff and two databases to the current agent task."""
    root = Path(root).resolve()
    cve = root / "cves" / cve_id
    diff = (cve / f"{cve_id}.diff").read_text(encoding="utf-8")
    vulnerable, fixed = (cve / f"{cve_id}-{side}" for side in ("vul", "fix"))
    for database in (vulnerable, fixed):
        if not (database / "codeql-database.yml").is_file():
            raise FileNotFoundError(f"Missing completed database: {database}")
    fingerprint = "QLCoder_hunk_context_v1\n" + diff + str(cve)
    for database in (vulnerable, fixed):
        fingerprint += (database / "codeql-database.yml").read_text(encoding="utf-8")
    return SimpleNamespace(
        cve_id=cve_id, rule_id=cve_id, language="java", cases=[],
        qlcoder_root=str(root), task_root=str(cve), source_dir=str(cve),
        database_path=str(vulnerable), vuln_db_path=str(vulnerable),
        fixed_db_path=str(fixed), annotations_path="", fix_commit_diff=diff,
        description=("Infer a general vulnerability detector from this repair diff. "
                     "Detect vulnerable behavior, not the added fix. Do not hard-code "
                     "CVE IDs, filenames or line numbers.\n\n```diff\n" + diff + "\n```"),
        output_dir=str(Path(output_dir).resolve()), model=model,
        max_iteration=max_iteration, working_dir=None,
        ast_cache=AST_COLLECTION,
        ast_key=hashlib.sha256(fingerprint.encode()).hexdigest(),
        guides_collection="codeql_java_guides",
        reference_collection="codeql_ql_reference",
        python_stdlib_collection="codeql_java_stdlib",
        catalog_collection="codeql_java_ql_catalog",
        local_queries_collection="codeql_java_queries",
        qll_collection="codeql_java_libraries",
        metaop_collection="codeql_java_metaops",
        cwe_collection="cwe_data",
        cve_collection="nist_cve_cache",
    )


def parse_changed_lines(diff):
    """Return each side's diff-region lines, including the diff's own context.

    Keeping hunk context supplies vulnerable AST when a fix only adds a guard.
    """
    sides = {"vulnerable": {}, "fixed": {}}
    old_path = new_path = None
    old_line = new_line = None
    for line in diff.splitlines():
        if line.startswith("diff --git "):
            old_line = new_line = None
        elif old_line is None and line.startswith("--- "):
            old_path = line[4:].split("\t")[0].removeprefix("a/")
        elif new_line is None and line.startswith("+++ "):
            new_path = line[4:].split("\t")[0].removeprefix("b/")
        elif line.startswith("@@ "):
            match = re.match(r"@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@", line)
            if match:
                old_line, new_line = map(int, match.groups())
        elif old_line is not None:
            if line.startswith("-"):
                sides["vulnerable"].setdefault(old_path, set()).add(old_line)
                old_line += 1
            elif line.startswith("+"):
                sides["fixed"].setdefault(new_path, set()).add(new_line)
                new_line += 1
            elif line.startswith(" "):
                sides["vulnerable"].setdefault(old_path, set()).add(old_line)
                sides["fixed"].setdefault(new_path, set()).add(new_line)
                old_line += 1
                new_line += 1
    return sides


def ast_query(changes):
    """Build QLCoder's location query, using full paths and side-specific lines."""
    conditions = []
    for path, lines in changes.items():
        if path == "/dev/null" or not path.endswith(".java"):
            continue
        ranges = []
        for line in sorted(lines):
            if ranges and line == ranges[-1][1] + 1:
                ranges[-1][1] = line
            else:
                ranges.append([line, line])
        for first, last in ranges:
            conditions.append(
                f"(l.getFile().getRelativePath() = {json.dumps(path)} and "
                f"l.getStartLine() <= {last} and l.getEndLine() >= {first})")
    return """import java
from Element e, Location l
where e.fromSource() and l = e.getLocation() and (%s)
select e, e.toString(), e.getAPrimaryQlClass(), l.getFile().getRelativePath(),
  l.getStartLine(), l.getEndLine(), l.getStartColumn(), l.getEndColumn()
""" % (" or ".join(conditions) or "1 = 0")


async def prepare_ast(task, output_dir, logger):
    """Extract both sides and cache exact AST documents in Java Chroma."""
    source = load_source(task.qlcoder_root)
    collection = get_chroma_client().get_or_create_collection(task.ast_cache)
    summary_id = task.ast_key + "_summary"
    cached = collection.get(ids=[summary_id])
    if cached["ids"]:
        return json.loads(cached["documents"][0])
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    # Needed for --prepare-only as well as the normal agent workspace.
    (output / "qlpack.yml").write_text(
        "name: local/qlcoder-ast\nversion: 0.0.1\ndependencies:\n  codeql/java-all: '*'\n",
        encoding="utf-8")
    changes = parse_changed_lines(task.fix_commit_diff)
    counts = {}
    for side, database in (("vulnerable", task.vuln_db_path), ("fixed", task.fixed_db_path)):
        query = output / f"ast_{side}_QLCoder.ql"
        query.write_text(ast_query(changes[side]), encoding="utf-8")
        csv_text = await source.ast.run_codeql_query_with_bqrs(
            str(query), database, str(output), logger)
        nodes = source.ast.parse_codeql_csv_output(csv_text)
        nodes = source.ast.filter_nodes_by_diff(nodes, changes[side])
        (output / f"ast_{side}_QLCoder.json").write_text(
            json.dumps(nodes, ensure_ascii=False, indent=2), encoding="utf-8")
        for start in range(0, len(nodes), 100):
            batch = nodes[start:start + 100]
            collection.upsert(
                ids=[f"{task.ast_key}_{side}_{i}" for i in range(start, start + len(batch))],
                documents=[source.ast.create_semantic_document(node, side) for node in batch],
                metadatas=[dict(cve_id=task.cve_id, db_type=side, cache_key=task.ast_key,
                               file=node["file"], start_line=node["start_line"]) for node in batch],
                # These are exact lookup records, never semantic-search vectors.
                embeddings=[[0.0] for _ in batch],
            )
        counts[side] = len(nodes)
    summary = dict(cve_id=task.cve_id, cache_key=task.ast_key,
                   collection=task.ast_cache, counts=counts)
    collection.upsert(ids=[summary_id], documents=[json.dumps(summary)],
                      metadatas=[dict(cve_id=task.cve_id, cache_key=task.ast_key,
                                      db_type="summary")], embeddings=[[0.0]])
    return summary


def ast_instructions(task, summary):
    """Tell synthesis/retry to retrieve all matching AST pages, not top-k hits."""
    parts = ["Read the repair-region AST from Chroma before writing/refining the query. "
             "Regions include the context lines already present in the diff, so an "
             "added guard also has pre-fix context. These are not full-source ASTs."]
    for side in ("vulnerable", "fixed"):
        where = {"$and": [{"cache_key": task.ast_key}, {"db_type": side}]}
        parts.append(
            f"{side}: {summary['counts'][side]} nodes. "
            f"chroma_get_documents(collection_name={json.dumps(task.ast_cache)}, "
            f"where={json.dumps(where)}, limit=100, offset=0)")
    parts.append("Increase offset by 100 until all nodes are read. Zero nodes is valid "
                 "for a side with no changed Java lines. Do not use semantic top-k search "
                 "on this AST cache. General CodeQL knowledge retrieval remains separate.")
    return "\n".join(parts)


async def evaluate_pair(task, query_path, output_dir, iteration, logger):
    """Run one query on both full DBs, then use QLCoder's method-level evaluator."""
    evaluator_type = load_source(task.qlcoder_root).evaluation.QueryEvaluator
    evaluations = {}
    for side, database in (("vulnerable", task.vuln_db_path), ("fixed", task.fixed_db_path)):
        sarif = Path(output_dir) / f"{side}_iter_{iteration}_QLCoder.sarif"
        process = await asyncio.create_subprocess_exec(
            CODEQL_PATH, "database", "analyze", database, query_path,
            "--format=sarif-latest", "--output", str(sarif), "--rerun",
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        stdout, stderr = await process.communicate()
        if process.returncode:
            raise RuntimeError(f"{side} execution failed: " + stderr.decode(errors="replace"))
        evaluator = evaluator_type(
            input_dir=output_dir, cve_id=task.cve_id, diff_file="",
            final_output_json_path=str(sarif.with_suffix(".json")),
            database_path=database, logger=logger)
        if not evaluator.fixed_locations["methods"]:
            raise ValueError(f"No target method labels in fix_info.csv for {task.cve_id}")
        evaluation = evaluator.evaluate_sarif_result(str(sarif), query_path, database)
        if "error" in evaluation:
            raise RuntimeError(evaluation["error"])
        evaluations[side] = evaluation
    return evaluations
