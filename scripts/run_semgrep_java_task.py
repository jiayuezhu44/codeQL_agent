"""Run the existing agent with process-local Semgrep Java input hooks."""
import asyncio
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
os.environ.setdefault('CODEQL_METAOP_COLLECTION', 'codeql_java_metaops')

if __name__ == '__main__':
    import ql_agent
    from semgrep_java_runtime import phase1, planning_context
    # Change only input preparation bindings in this process. Evaluation, retry,
    # success criteria and the underlying files remain exactly as before.
    ql_agent.run_phase1 = phase1
    ql_agent.build_planning_context = planning_context
    raise SystemExit(asyncio.run(ql_agent.main()))
