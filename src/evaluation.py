#!/usr/bin/env python3

from __future__ import annotations

import json
import logging
from typing import List, Optional
from urllib.parse import unquote, urlparse


class RuleQueryEvaluator:
    """Evaluate one rule's SARIF alerts against line-range annotations."""

    def __init__(self, annotations_path: str, rule_id: str,
                 logger: Optional[logging.Logger] = None):
        self.annotations_path = annotations_path
        self.rule_id = rule_id
        self.logger = logger or logging.getLogger(__name__)

    @staticmethod
    def _normalize_path(path: str) -> str:
        parsed = urlparse(path)
        normalized = unquote(parsed.path if parsed.scheme == "file" else path)
        return normalized.replace("\\", "/").lstrip("./")

    def _extract_primary_location(self, result: dict) -> Optional[dict]:
        """Extract the primary file and start line from one SARIF result."""
        locations = result.get("locations") or []
        if not locations:
            return None

        physical = locations[0].get("physicalLocation", {})
        uri = physical.get("artifactLocation", {}).get("uri")
        start_line = physical.get("region", {}).get("startLine")
        if not uri or not isinstance(start_line, int):
            return None

        return {
            "file_path": self._normalize_path(uri),
            "start_line": start_line,
        }

    def _find_all_matching_samples(
        self, location: dict, samples: List[dict]
    ) -> List[dict]:
        """Return annotations containing the result's primary start line."""
        return [
            sample
            for sample in samples
            if self._normalize_path(sample["file_path"])
            == location["file_path"]
            and sample["start_line"]
            <= location["start_line"]
            <= sample["end_line"]
        ]

    def _load_samples(self) -> List[dict]:
        with open(self.annotations_path, "r", encoding="utf-8") as annotations_file:
            annotations = json.load(annotations_file)
        if annotations.get("schema_version") != 1:
            raise ValueError("Expected annotations schema_version=1")
        if annotations.get("rule_id") != self.rule_id:
            raise ValueError(
                f"Annotation rule_id {annotations.get('rule_id')!r} does not match {self.rule_id!r}"
            )
        return annotations.get("samples", [])

    def evaluate_sarif_result(self, sarif_path: str) -> dict:
        import json

        samples = self._load_samples()

        with open(sarif_path, "r", encoding="utf-8") as f:
            sarif = json.load(f)

        positive = [s for s in samples if s["label"] == 1]
        negative = [s for s in samples if s["label"] == 0]

        positive_ids = {s["sample_id"] for s in positive}
        negative_ids = {s["sample_id"] for s in negative}

        # 每个样本是否至少被一条告警命中
        matched_positive_ids = set()
        hit_negative_ids = set()

        # 辅助诊断：不直接混入样本级 FP
        unmatched_results = []
        unlocalizable_results = []
        duplicate_positive_results = []
        repeated_negative_results = []

        num_results = 0

        for run_idx, run in enumerate(sarif.get("runs", [])):
            for result_idx, result in enumerate(run.get("results", [])):
                num_results += 1

                # 为每条告警建立可追踪的标识
                result_id = {
                    "run_index": run_idx,
                    "result_index": result_idx,
                    "rule_id": result.get("ruleId"),
                }

                location = self._extract_primary_location(result)

                if location is None:
                    unlocalizable_results.append(result_id)
                    continue

                # 返回所有匹配的标注样本
                matches = self._find_all_matching_samples(location, samples)

                positive_matches = [
                    s for s in matches if s["label"] == 1
                ]
                negative_matches = [
                    s for s in matches if s["label"] == 0
                ]

                # 前置条件：正负例区间已通过独立校验，
                # 不允许正负标签在同一位置重叠。
                if positive_matches and negative_matches:
                    raise ValueError(
                        f"Annotation conflict at {location}"
                    )

                if positive_matches:
                    for sample in positive_matches:
                        sample_id = sample["sample_id"]

                        if sample_id in matched_positive_ids:
                            duplicate_positive_results.append({
                                **result_id,
                                "sample_id": sample_id,
                                "location": location,
                            })
                        else:
                            matched_positive_ids.add(sample_id)

                elif negative_matches:
                    for sample in negative_matches:
                        sample_id = sample["sample_id"]

                        if sample_id in hit_negative_ids:
                            repeated_negative_results.append({
                                **result_id,
                                "sample_id": sample_id,
                                "location": location,
                            })
                        else:
                            hit_negative_ids.add(sample_id)

                else:
                    unmatched_results.append({
                        **result_id,
                        "location": location,
                    })

        # 样本级混淆矩阵
        tp = len(matched_positive_ids & positive_ids)
        fn = len(positive_ids - matched_positive_ids)

        fp = len(hit_negative_ids & negative_ids)
        tn = len(negative_ids - hit_negative_ids)

        # 样本级评价指标
        precision = tp / (tp + fp) if tp + fp else None
        recall = tp / (tp + fn) if tp + fn else None

        f1 = (
            2 * precision * recall / (precision + recall)
            if precision is not None
            and recall is not None
            and precision + recall > 0
            else (
                0.0
                if precision is not None
                and recall is not None
                else None
            )
        )

        # 生成可序列化的结果明细
        matched_positive = [
            s for s in positive
            if s["sample_id"] in matched_positive_ids
        ]
        missed_positive = [
            s for s in positive
            if s["sample_id"] not in matched_positive_ids
        ]
        hit_negative = [
            s for s in negative
            if s["sample_id"] in hit_negative_ids
        ]
        missed_negative = [
            s for s in negative
            if s["sample_id"] not in hit_negative_ids
        ]

        return {
            # 样本级主指标
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "tn": tn,
            "precision": precision,
            "recall": recall,
            "f1": f1,

            # 数据规模
            "num_results": num_results,
            "num_positive_samples": len(positive),
            "num_negative_samples": len(negative),

            # 样本级明细
            "matched_positive_samples": matched_positive,
            "missed_positive_samples": missed_positive,
            "hit_negative_samples": hit_negative,
            "missed_negative_samples": missed_negative,

            # 告警级诊断：不混入样本级 FP
            "num_unmatched_results": len(unmatched_results),
            "unmatched_results": unmatched_results,

            "num_unlocalizable_results": len(unlocalizable_results),
            "unlocalizable_results": unlocalizable_results,

            "num_duplicate_positive_results":
                len(duplicate_positive_results),
            "duplicate_positive_results": duplicate_positive_results,

            "num_repeated_negative_results":
                len(repeated_negative_results),
            "repeated_negative_results": repeated_negative_results,
        }


# Standalone single-rule evaluation
if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 4:
        print(
            "Usage: python evaluation.py "
            "<annotations.json> <rule_id> <sarif_file>"
        )
        sys.exit(1)
    
    annotations_path = sys.argv[1]
    rule_id = sys.argv[2]
    sarif_file = sys.argv[3]
    
    evaluator = RuleQueryEvaluator(annotations_path, rule_id)
    result = evaluator.evaluate_sarif_result(sarif_file)
    
    print(json.dumps(result, ensure_ascii=False, indent=2))
