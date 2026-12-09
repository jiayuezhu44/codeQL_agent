"""Read-only Chroma MCP with a per-experiment collection allowlist."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from config import get_chroma_client
from mcp import types
from mcp.server.fastmcp import FastMCP


class _CallLimiter:
    def __init__(self, max_calls: int):
        if max_calls < 1:
            raise ValueError("max_calls must be at least 1")
        self.max_calls = max_calls
        self.calls = 0

    def consume(self, tool_name: str) -> None:
        if self.calls >= self.max_calls:
            raise RuntimeError(
                f"Chroma MCP call limit reached ({self.max_calls}); "
                f"refusing additional call to {tool_name}"
            )
        self.calls += 1


def create_server(client, allowed_collections, library_only=(), max_calls=50):
    allowed = frozenset(allowed_collections)
    limiter = _CallLimiter(max_calls)

    def filtered(name, where):
        if name not in library_only:
            return where
        required = {"type": "library"}
        return {"$and": [required, where]} if where else required
    server = FastMCP("chroma")

    def collection(name):
        if name not in allowed:
            raise ValueError(f"Collection is not enabled for this experiment: {name}")
        return client.get_collection(name)

    read_only = types.ToolAnnotations(
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    )

    @server.tool(annotations=read_only)
    def chroma_query_documents(collection_name: str, query_texts: list[str],
                               n_results: int = 3, where: dict | None = None,
                               where_document: dict | None = None) -> dict:
        """Search enabled knowledge sources by natural-language meaning."""
        limiter.consume("chroma_query_documents")
        return collection(collection_name).query(
            query_texts=query_texts, n_results=n_results, where=filtered(collection_name, where),
            where_document=where_document, include=["documents", "metadatas", "distances"])

    @server.tool(annotations=read_only)
    def chroma_get_documents(collection_name: str, ids: list[str] | None = None,
                             where: dict | None = None, limit: int = 100,
                             offset: int = 0, where_document: dict | None = None) -> dict:
        """Read exact documents from an enabled collection."""
        limiter.consume("chroma_get_documents")
        result = collection(collection_name).get(
            ids=ids, where=filtered(collection_name, where), limit=limit, offset=offset,
            where_document=where_document, include=["documents", "metadatas"])
        if ids is None and not result.get("ids"):
            result["pagination_complete"] = True
            result["message"] = (
                "The catalog is fully read. Stop pagination immediately and continue "
                "with analysis; do not request this catalog again."
            )
        return result

    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-calls", type=int, default=50)
    parser.add_argument("--allow", nargs="+", required=True)
    parser.add_argument("--library-only", nargs="*", default=[])
    args = parser.parse_args()
    create_server(
        get_chroma_client(), args.allow, args.library_only, max_calls=args.max_calls
    ).run(transport="stdio")


if __name__ == "__main__":
    main()
