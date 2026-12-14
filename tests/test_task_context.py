import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from task_context import build_planning_context, load_labeled_source


class TaskContextTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root / "source"
        self.source.mkdir()
        self.code = "import module\nfoo()\nbar()\nbaz()\n"
        (self.source / "shared.py").write_text(self.code, encoding="utf-8")
        self.task = SimpleNamespace(rule_id="rule_A", source_dir=str(self.source),
                                    annotations_path=str(self.root / "annotations.json"))
        def sample(rule, sid, line, label):
            return dict(rule_id=rule, sample_id=sid, label=label, file_path="shared.py",
                        anchor_line=line, start_line=line, end_line=line)
        self.data = dict(schema_version=1, rule_id="rule_A", samples=[
            sample("rule_A", "positive", 2, 1), sample("rule_A", "negative", 3, 0),
            sample("rule_B", "other_rule", 4, 1),
        ])

    def save(self):
        Path(self.task.annotations_path).write_text(json.dumps(self.data), encoding="utf-8")

    def test_full_source_current_rule_and_anchor_positions(self):
        self.save()
        before = (self.source / "shared.py").read_bytes()
        result = build_planning_context(self.task, {"success": True})
        self.assertIn(">>> positive | POSITIVE | alert range: 2-2\n   2 | foo()", result)
        self.assertIn(">>> negative | NEGATIVE | alert range: 3-3\n   3 | bar()", result)
        self.assertNotIn("other_rule", result)
        self.assertNotIn("rule_B", result)
        self.assertIn("Unlabeled code is context, not automatically a negative example.", result)
        rendered = [line.split(" | ", 1)[1] for line in result.splitlines()
                    if " | " in line and line.split(" | ", 1)[0].strip().isdigit()]
        self.assertEqual(rendered, self.code.splitlines())
        self.assertEqual((self.source / "shared.py").read_bytes(), before)

    def test_invalid_labels_and_locations_are_rejected(self):
        for change in ({"label": 2}, {"label": True}, {"anchor_line": 9},
                       {"start_line": 0}, {"end_line": 99},
                       {"file_path": "../shared.py"}, {"file_path": "wrong.py"}):
            with self.subTest(change=change):
                original = dict(self.data["samples"][0])
                self.data["samples"][0].update(change)
                self.save()
                with self.assertRaises(ValueError):
                    load_labeled_source(self.task)
                self.data["samples"][0] = original

    def test_wrong_task_rule_is_rejected(self):
        self.data["rule_id"] = "rule_B"
        self.save()
        with self.assertRaisesRegex(ValueError, "rule_id"):
            load_labeled_source(self.task)

    def test_missing_explicit_ast_is_not_silently_omitted(self):
        self.save()
        with self.assertRaises(FileNotFoundError):
            build_planning_context(self.task, {
                "success": True, "output_files": {"ast_csv": str(self.root / "missing.csv")},
            })
