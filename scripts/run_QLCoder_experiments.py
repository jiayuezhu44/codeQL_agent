"""Run the two Java no-MetaOp modes against existing QLCoder CVE databases."""
import argparse
import asyncio
import json
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from src.adapter_QLCoder import make_task, prepare_ast
from src.ql_agent_QLCoder import QLAgentQLCoder

MODES = ("rag_atomic_no_metaop_mcp", "rag_whole_no_metaop_mcp", "rag_atomic_mcp")


async def run(args):
    """Process selected CVEs/modes sequentially and write a durable batch summary."""
    cves = args.cve if args.cve else sorted(p.name for p in (args.qlcoder_root / "cves").glob("CVE-*") if p.is_dir())
    args.output_dir.mkdir(parents=True, exist_ok=True)
    reports = []
    for cve in cves:
        modes = ["prepare"] if args.prepare_only else args.modes
        for mode in modes:
            try:
                task = make_task(args.qlcoder_root, cve, args.output_dir / mode,
                                 args.model, args.max_iteration)
                if args.prepare_only:
                    summary = await prepare_ast(task, args.output_dir / cve / "ast", logging.getLogger(__name__))
                    report = dict(success=True, ast=summary)
                else:
                    agent = QLAgentQLCoder(
                        working_dir=str(ROOT), model=args.model, ablation_mode=mode,
                        use_codeql_compile_mcp=True)
                    # Existing retry history already persists outputs; AST has its own cache.
                    result = await agent.run_iterative_analysis(task, use_cache=False)
                    report = {k: v for k, v in result.items() if k != "phase3_iterations"}
            except Exception as exc:
                report = dict(success=False, error=str(exc))
            reports.append(dict(cve_id=cve, mode=mode, **report))
            (args.output_dir / "summary_QLCoder.json").write_text(
                json.dumps(reports, ensure_ascii=False, indent=2), encoding="utf-8")
            print(json.dumps(reports[-1], ensure_ascii=False), flush=True)
    return 0 if reports and all(row["success"] for row in reports) else 1


def main():
    """Parse explicit CVE selection, source root, modes and preparation-only option."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--qlcoder-root", type=Path, required=True)
    selected = parser.add_mutually_exclusive_group(required=True)
    selected.add_argument("--cve", nargs="+")
    selected.add_argument("--all", action="store_true")
    parser.add_argument("--modes", nargs="+", choices=MODES, default=list(MODES[:2]))
    parser.add_argument("--model", default="gpt-5.6-luna")
    parser.add_argument("--max-iteration", type=int, default=5, choices=range(1, 101),
                        metavar="1..100", help="Iteration limit per task (default: 5, hard maximum: 100)")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "output" / "QLCoder")
    parser.add_argument("--prepare-only", action="store_true", help="Cache dual AST without calling the LLM")
    args = parser.parse_args()
    if not args.prepare_only:
        from check_java_knowledge import check_java_knowledge
        check_java_knowledge(any("_no_metaop" not in m for m in args.modes))
    args.qlcoder_root = args.qlcoder_root.resolve()
    args.output_dir = args.output_dir.resolve()
    logging.basicConfig(level=logging.INFO)
    raise SystemExit(asyncio.run(run(args)))


if __name__ == "__main__":
    main()
