"""Read-only Chroma MCP with a per-experiment collection allowlist."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from config import get_chroma_client
from mcp import types
from mcp.server.fastmcp import FastMCP


def create_server(client, allowed_collections):
    allowed = frozenset(allowed_collections)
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
        return collection(collection_name).query(
            query_texts=query_texts, n_results=n_results, where=where,
            where_document=where_document, include=["documents", "metadatas", "distances"])

    @server.tool(annotations=read_only)
    def chroma_get_documents(collection_name: str, ids: list[str] | None = None,
                             where: dict | None = None, limit: int = 100,
                             offset: int = 0, where_document: dict | None = None) -> dict:
        """Read exact documents from an enabled collection."""
        return collection(collection_name).get(
            ids=ids, where=where, limit=limit, offset=offset,
            where_document=where_document, include=["documents", "metadatas"])

    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow", nargs="+", required=True)
    args = parser.parse_args()
    create_server(get_chroma_client(), args.allow).run(transport="stdio")


if __name__ == "__main__":
    main()
