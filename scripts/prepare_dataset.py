#!/usr/bin/env python3
"""Prepare single-version Python tasks from downloaded fixtures; no Git/diffs."""

import argparse
import ast
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import re
import tokenize
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlparse
from urllib.request import Request, urlopen

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = PROJECT_ROOT / "datasets/ha_pilot_5.csv"
TAG = re.compile(r"#\s*(ruleid|ok|todoruleid|todook)\s*:\s*(.+)")
GITHUB_BLOB = re.compile(
    r"^/semgrep/semgrep-rules/blob/([0-9a-f]{40})/(.+)$"
)


def raw_github_url(source_url, expected_path):
    """Convert a pinned semgrep-rules blob URL to its raw URL."""
    parsed = urlparse(source_url)
    match = GITHUB_BLOB.fullmatch(parsed.path)
    if parsed.scheme != "https" or parsed.netloc != "github.com" or not match:
        raise ValueError(f"Expected a pinned semgrep-rules GitHub URL: {source_url}")
    commit, repository_path = match.groups()
    if repository_path != Path(expected_path).as_posix():
        raise ValueError(
            f"URL path does not match manifest path: {repository_path} != {expected_path}"
        )
    encoded_path = "/".join(quote(part) for part in repository_path.split("/"))
    return f"https://raw.githubusercontent.com/semgrep/semgrep-rules/{commit}/{encoded_path}", commit


def download_bytes(url, attempts=3):
    request = Request(url, headers={"User-Agent": "code-my-dataset-preparer/1.0"})
    last_error = None
    for _ in range(attempts):
        try:
            with urlopen(request, timeout=60) as response:
                return response.read()
        except (HTTPError, URLError, TimeoutError) as error:
            last_error = error
    raise OSError(f"Download failed after {attempts} attempts: {url}: {last_error}")


def download_sources(rows, raw_dir, manifest_path, force=False):
    """Download all pinned inputs, verify conflicts, then write them."""
    pending, records = [], []
    seen_paths = set()
    for row in rows:
        files = []
        for kind, path_field, url_field in (
            ("rule", "rule_file", "url"),
            ("test", "test_file", "test_url"),
        ):
            relative_path = row[path_field]
            destination = relative_file(raw_dir, relative_path)
            if destination in seen_paths:
                raise ValueError(f"Duplicate download destination: {destination}")
            seen_paths.add(destination)
            raw_url, commit = raw_github_url(row[url_field], relative_path)
            content = download_bytes(raw_url)
            if destination.exists() and destination.read_bytes() != content and not force:
                raise ValueError(
                    f"Downloaded content differs from {destination}; use --force to replace it"
                )
            pending.append((destination, content))
            files.append({
                "kind": kind,
                "path": (Path("raw") / relative_path).as_posix(),
                "source_url": row[url_field],
                "raw_url": raw_url,
                "commit": commit,
                "sha256": hashlib.sha256(content).hexdigest(),
                "bytes": len(content),
            })
        records.append({
            "rule_id": row["rule_id"],
            "rule_file": row["rule_file"],
            "test_file": row["test_file"],
            "files": files,
        })

    for destination, content in pending:
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)
    try:
        source_manifest = manifest_path.resolve().relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        source_manifest = str(manifest_path.resolve())
    payload = {
        "schema_version": 1,
        "source_manifest": source_manifest,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "task_count": len(records),
        "file_count": len(pending),
        "records": records,
    }
    download_manifest = raw_dir.parent / "download_manifest.json"
    download_manifest.parent.mkdir(parents=True, exist_ok=True)
    download_manifest.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return download_manifest, len(pending)


def extract_annotations(text, rule_id, file_name):
    """Remove answer comments without changing line numbers or Python AST."""
    tree = ast.parse(text)
    tokens = list(tokenize.generate_tokens(io.StringIO(text).readline))
    lines = text.splitlines(keepends=True)
    samples = []
    ignored = {tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE,
               tokenize.INDENT, tokenize.DEDENT, tokenize.ENDMARKER}
    for index, token in enumerate(tokens):
        if token.type != tokenize.COMMENT:
            continue
        match = TAG.fullmatch(token.string.strip())
        if not match:
            continue
        kind, ids = match.groups()
        row, column = token.start
        lines[row - 1] = (lines[row - 1][:column] +
                          " " * len(token.string) + lines[row - 1][token.end[1]:])
        if rule_id not in re.split(r"[\s,]+", ids.strip()):
            continue
        if kind.startswith("todo") or text.splitlines()[row - 1][:column].strip():
            raise ValueError(f"Unsupported/ambiguous annotation at line {row}")
        following = next((t for t in tokens[index + 1:] if t.type not in ignored), None)
        if following is None:
            raise ValueError(f"No code after annotation at line {row}")
        anchor = following.start[0]
        nodes = [n for n in ast.walk(tree)
                 if isinstance(n, (ast.stmt, ast.expr)) and n.lineno == anchor]
        statements = [n for n in nodes if isinstance(n, ast.stmt)]
        candidates = statements or nodes
        if not candidates:
            raise ValueError(f"No AST range for annotation at line {row}")
        # Before a def: cover that function. Inside a list: cover the expression.
        node = min(candidates, key=lambda n: n.col_offset)
        end = node.end_lineno
        if any(anchor <= s["end_line"] and s["start_line"] <= end for s in samples):
            raise ValueError(f"Overlapping annotation ranges at line {anchor}")
        samples.append({
            "rule_id": rule_id, "sample_id": f"sample_{len(samples) + 1:03d}",
            "label": int(kind == "ruleid"), "file_path": file_name,
            "anchor_line": anchor, "start_line": anchor, "end_line": end,
        })
    cleaned = "".join(lines)
    if ast.dump(ast.parse(cleaned)) != ast.dump(tree):
        raise ValueError("Removing annotations changed the Python AST")
    return cleaned, samples


def relative_file(root, value):
    path = (root / value).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError(f"Path escapes input directory: {value}")
    return path


def prepare_rule(row, raw_dir, output_dir, force=False):
    rule_id = row["rule_id"]
    if not re.fullmatch(r"[\w.-]+", rule_id) or rule_id in {".", ".."}:
        raise ValueError(f"Invalid rule_id: {rule_id}")
    rule_path = relative_file(raw_dir, row["rule_file"])
    source_path = relative_file(raw_dir, row["test_file"])
    rules = yaml.safe_load(rule_path.read_text(encoding="utf-8"))["rules"]
    matching = [r for r in rules if r["id"] == rule_id]
    if len(matching) != 1 or not str(matching[0].get("message", "")).strip():
        raise ValueError(f"Expected one rule with a message: {rule_id}")
    cleaned, samples = extract_annotations(
        source_path.read_text(encoding="utf-8"), rule_id, source_path.name)
    for label, field in ((1, "positives"), (0, "negatives")):
        count = sum(s["label"] == label for s in samples)
        if count != int(row[field]):
            raise ValueError(f"{field}: CSV={row[field]}, extracted={count}")
    task = {
        "schema_version": 1, "rule_id": rule_id, "language": "python",
        "description": matching[0]["message"],
        "source_dir": "source", "annotations_file": "annotations.json",
        "database_dir": "database",
    }
    annotations = {
        "schema_version": 1, "rule_id": rule_id,
        "match_policy": "alert_start_line_in_inclusive_range", "samples": samples,
    }
    contents = {
        "task.json": json.dumps(task, ensure_ascii=False, indent=2) + "\n",
        "annotations.json": json.dumps(annotations, ensure_ascii=False, indent=2) + "\n",
        f"source/{source_path.name}": cleaned,
    }
    destination = output_dir / rule_id
    # Check all conflicts first; --force does not remove existing databases.
    for name, content in contents.items():
        path = destination / name
        if path.exists() and path.read_text(encoding="utf-8") != content and not force:
            raise ValueError(f"Existing content differs: {path}; use --force")
    for name, content in contents.items():
        path = destination / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")
    return len(samples)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--raw-dir", type=Path)
    parser.add_argument("--output-dir", type=Path)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--rule-id")
    group.add_argument("--all", action="store_true")
    parser.add_argument("--download", action="store_true",
                        help="Download pinned YAML and test files before preparing")
    parser.add_argument("--download-only", action="store_true",
                        help="Download and verify inputs without creating prepared tasks")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    raw_dir = args.raw_dir or args.manifest.with_suffix("") / "raw"
    output_dir = args.output_dir or args.manifest.with_suffix("") / "prepared"
    try:
        with args.manifest.open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream))
        ids = [r["rule_id"] for r in rows]
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate rule_id in manifest")
        if args.rule_id:
            rows = [r for r in rows if r["rule_id"] == args.rule_id]
        if not rows:
            raise ValueError("No matching rules in manifest")
    except (OSError, ValueError, KeyError) as exc:
        print(f"Failed: {exc}")
        return 1
    if args.download or args.download_only:
        try:
            download_manifest, count = download_sources(
                rows, raw_dir, args.manifest, args.force
            )
            print(f"Downloaded and verified {count} files")
            print(f"Download manifest: {download_manifest.resolve()}")
        except (OSError, ValueError, KeyError) as exc:
            print(f"Download failed: {exc}")
            return 1
    if args.download_only:
        return 0
    failed = 0
    for row in rows:
        try:
            count = prepare_rule(row, raw_dir, output_dir, args.force)
            print(f'{row["rule_id"]}: prepared {count} labels')
        except (OSError, ValueError, KeyError, SyntaxError, tokenize.TokenError, yaml.YAMLError) as exc:
            failed += 1
            print(f'{row["rule_id"]}: FAILED: {exc}')
    print(f"Tasks: {len(rows)}; successful: {len(rows) - failed}; failed: {failed}")
    print(f"Output: {output_dir.resolve()}")
    return int(failed > 0)


if __name__ == "__main__":
    raise SystemExit(main())
