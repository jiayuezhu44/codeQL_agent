"""Per-Codex-invocation compilation tool; candidates never become final artifacts."""
import argparse
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from query_subagents_evaluation import CompilationSubagent


class CompileTool:
    def __init__(self, query_dir, compiler=None, max_calls=5, timeout_seconds=90):
        self.query_dir = Path(query_dir).resolve()
        if not (self.query_dir / "qlpack.yml").is_file():
            raise ValueError("query_dir must contain the workflow qlpack.yml")
        self.compiler = compiler or CompilationSubagent()
        self.max_calls = max_calls
        self.timeout_seconds = timeout_seconds
        self.calls = 0

    async def compile(self, query_text: str) -> str:
        if self.calls >= self.max_calls:
            return ("COMPILATION LIMIT REACHED: save the latest candidate and hand off."
                    f"\nRemaining compile calls: 0/{self.max_calls}")
        self.calls += 1
        # A child directory inherits the query pack and contains all candidate artifacts.
        with tempfile.TemporaryDirectory(prefix=".compile_candidate_", dir=self.query_dir) as directory:
            query = Path(directory) / "candidate.ql"
            query.write_text(query_text, encoding="utf-8")
            result = await self.compiler.compile_query(str(query), timeout_seconds=self.timeout_seconds)
            summary = ("COMPILATION TIMEOUT" if result.get("timed_out") else
                       self.compiler.summarize_compilation_errors(result))
        return f"{summary}\nRemaining compile calls: {self.max_calls - self.calls}/{self.max_calls}"


def main():
    from mcp.server.fastmcp import FastMCP
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query-dir", required=True)
    args = parser.parse_args()
    tool = CompileTool(args.query_dir)
    server = FastMCP("codeql_compile")

    @server.tool()
    async def codeql_compile(query_text: str) -> str:
        """Compile complete QL text; maximum 5 calls per iteration, 90 seconds each."""
        return await tool.compile(query_text)

    server.run(transport="stdio")


if __name__ == "__main__":
    main()
