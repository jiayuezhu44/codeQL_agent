"""Build task evidence without changing source files or per-mode prompts."""

import json
from pathlib import Path

try:
    from .ast_extraction import resolve_single_source_file
except ImportError:
    from ast_extraction import resolve_single_source_file


def load_labeled_source(task):
    """Load the complete single-file source and only the current rule's labels."""
    source_root = Path(task.source_dir).resolve()
    source_path = resolve_single_source_file(task)
    relative_path = source_path.relative_to(source_root).as_posix()
    text = source_path.read_text(encoding="utf-8")
    annotations = json.loads(Path(task.annotations_path).read_text(encoding="utf-8"))
    if annotations.get("schema_version") != 1:
        raise ValueError("Expected annotations schema_version=1")
    if annotations.get("rule_id") != task.rule_id:
        raise ValueError("Annotations rule_id does not match the current task")
    records = annotations.get("samples")
    if not isinstance(records, list):
        raise ValueError("Annotations samples must be a list")
    samples = []
    seen = set()
    line_count = len(text.splitlines())
    for record in records:
        if record.get("rule_id") != task.rule_id:
            continue
        sample_id = record.get("sample_id")
        if not isinstance(sample_id, str) or not sample_id or sample_id in seen:
            raise ValueError("Missing or duplicate sample_id")
        if type(record.get("label")) is not int or record["label"] not in (0, 1):
            raise ValueError(f"Invalid label for {sample_id}")
        file_path = record.get("file_path")
        if not isinstance(file_path, str) or not file_path:
            raise ValueError(f"Missing file_path for {sample_id}")
        resolved = (source_root / file_path.replace("\\", "/")).resolve()
        if not resolved.is_relative_to(source_root) or resolved != source_path:
            raise ValueError(f"Label file does not match source: {sample_id}")
        anchor, start, end = (record.get(key) for key in ("anchor_line", "start_line", "end_line"))
        if any(type(value) is not int for value in (anchor, start, end)) or not (
            1 <= start <= anchor <= end <= line_count
        ):
            raise ValueError(f"Invalid source line range for {sample_id}")
        seen.add(sample_id)
        samples.append(dict(record))
    if not samples:
        raise ValueError(f"No labels for current rule: {task.rule_id}")
    return {"rule_id": task.rule_id, "file_path": relative_path, "text": text}, samples


def render_labeled_source(source, samples):
    """Display labels beside anchor lines; line numbers remain source-relative."""
    markers = {}
    for sample in sorted(samples, key=lambda s: (s["anchor_line"], s["sample_id"])):
        label = "POSITIVE" if sample["label"] == 1 else "NEGATIVE"
        markers.setdefault(sample["anchor_line"], []).append(
            f'>>> {sample["sample_id"]} | {label} | alert range: '
            f'{sample["start_line"]}-{sample["end_line"]}'
        )
    lines = [
        "## Labeled Test Code",
        f'Rule: {source["rule_id"]}',
        "POSITIVE = this rule should report an alert in the marked range.",
        "NEGATIVE = this rule should not report an alert in the marked range.",
        "Unlabeled code is context, not automatically a negative example.",
        "Labels describe rule expectations, not proof of exploitability or safety.",
        "Numbers before | are original source line numbers; >>> markers are not source code.",
        "Use this evidence to understand rule semantics; do not hard-code sample IDs or locations.",
        f'File: {source["file_path"]}',
        "",
    ]
    for number, line in enumerate(source["text"].splitlines(), 1):
        lines.extend(markers.get(number, []))
        lines.append(f"{number:4} | {line}")
    return "\n".join(lines)


def build_planning_context(task, ast_result):
    """Use only this run's AST result; never discover or reuse a stale AST file."""
    if getattr(task, "cases", None):
        try:
            from .java_autochecker import planning_context
        except ImportError:
            from java_autochecker import planning_context
        return planning_context(task, ast_result)
    source, samples = load_labeled_source(task)
    if not ast_result.get("success"):
        raise ValueError("Cannot build planning context from a failed AST stage")
    ast_path = ast_result.get("output_files", {}).get("ast_csv")
    if ast_path:
        ast_text = Path(ast_path).read_text(encoding="utf-8")
        if not ast_text.strip():
            raise ValueError("AST CSV is empty")
    else:
        ast_text = "Not provided for this experiment mode."
    return render_labeled_source(source, samples) + "\n\n## AST Evidence\n" + ast_text + "\n"
