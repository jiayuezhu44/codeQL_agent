"""QLCoder-specific prompt additions.

This module deliberately keeps the original prompt implementation unchanged.
The QLCoder backend first builds the normal prompt and then inserts the dataset
contract below.  This makes the adaptation small and keeps future changes to
the original prompt reusable.
"""

from __future__ import annotations

from typing import Any


def _task_value(task: Any, name: str, default: str = "") -> str:
    if isinstance(task, dict):
        value = task.get(name, default)
    else:
        value = getattr(task, name, default)
    return str(value or default)


def _insert_before(prompt: str, marker: str, addition: str) -> str:
    """Insert a QLCoder block before a stable heading, or append as fallback."""
    if marker in prompt:
        return prompt.replace(marker, f"{addition.rstrip()}\n\n{marker}", 1)
    return f"{prompt.rstrip()}\n\n{addition.rstrip()}\n"


def _dataset_contract(task: Any) -> str:
    cve_id = _task_value(task, "task_id", _task_value(task, "cve_id", "this CVE"))
    return f"""## QLCoder Dataset Contract

This task is a vulnerability-rule synthesis task for **{cve_id}**.

- The input patch is the ground-truth repair diff. Removed (`-`) lines describe
  vulnerable behavior; added (`+`) lines describe the corresponding fixed
  behavior. Use the surrounding context only to understand the changed logic.
- Two complete CodeQL databases exist for evaluation: the **vulnerable**
  database is built before the repair, and the **fixed** database is built
  after the repair. The full source trees are evaluation infrastructure, not
  additional prompt input.
- The local AST supplied for the two sides is centered on the changed lines.
  Treat it as structural evidence: identify the relevant classes, methods,
  calls and relations without assuming that every AST node is itself a target.
- The objective is a CodeQL query that reports the target vulnerable methods
  in the vulnerable database and does not report the repaired counterparts in
  the fixed database. Do not merely recognize that a diff exists or match file
  names/line numbers from this one example.
"""


def augment_phase2_prompt(prompt: str, task: Any) -> str:
    """Explain how Phase 2 should interpret the diff and the two local ASTs."""
    block = _dataset_contract(task) + """
### Phase 2 focus

Compare the vulnerable-side and fixed-side changed-line ASTs. Extract the
semantic distinction introduced by the repair, then express that distinction
as reusable CodeQL predicates rather than patch-specific constants.
"""
    return _insert_before(prompt, "## Analysis Task", block)

def augment_phase3_prompt(prompt: str, task: Any) -> str:
    """State the paired-database detection objective before query generation."""
    block = _dataset_contract(task) + """
### Phase 3 success condition

Generate a compilable query and use the execution feedback from both databases
as the oracle: preserve vulnerable-side target hits while eliminating
fixed-side hits. A query is not successful merely because it compiles or
returns some result.
"""
    return _insert_before(prompt, "## Analysis Task", block)


def augment_refinement_prompt(prompt: str, task: Any) -> str:
    """Tell retries how to turn paired evaluation feedback into a focused fix."""
    block = _dataset_contract(task) + """
### Retry interpretation

Use concrete compilation errors to repair syntax or APIs. For execution
feedback, treat missed vulnerable targets as under-approximation and fixed-side
hits as over-approximation. Change the smallest relevant predicate first and
retain behavior already validated by the previous iteration.
"""
    return _insert_before(prompt, "## Analysis Task", block)
