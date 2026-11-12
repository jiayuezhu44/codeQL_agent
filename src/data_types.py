#!/usr/bin/env python3

from dataclasses import dataclass
from typing import Optional, Any

@dataclass
class IterationResult:
    """Container for single iteration results"""
    iteration_number: int
    query_path: Optional[str] = None
    compilation_summary: Optional[str] = None
    execution_summary: Optional[str] = None
    success: bool = False
    error: Optional[str] = None
    context_length: int = 0
    # Single-database alert count; retain the field name used by ql_agent.
    vulnerable_results: int = 0
    compilation_successful: bool = False
    # Detailed evaluation information for feedback
    vuln_eval_result: Optional[Any] = None
    plan: str = ""
    plan_status: str = "not_provided"
