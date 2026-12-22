"""Read-only Chroma MCP with a per-experiment collection allowlist."""

import argparse
import json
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


def create_server(client, allowed_collections, library_only=(), max_calls=50,
                  catalog_mode="compact", catalog_collections=()):
    if catalog_mode not in ("full", "compact", "two-stage"):
        raise ValueError("Invalid catalog mode")
    allowed = frozenset(allowed_collections)
    catalogs = frozenset(catalog_collections)
    limiter = _CallLimiter(max_calls)

    def filtered(name, where):
        if catalog_mode == 'two-stage' and name in catalogs:
            raise ValueError('Use MetaOp pagination or exact candidate resolution')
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
        if collection_name in catalogs and ids is None:
            tool = ("chroma_get_catalog_page_full" if catalog_mode == "full"
                    else "chroma_get_catalog_page")
            raise ValueError(
                f"Catalog scans must use {tool}; generic pagination is disabled "
                "so oversized pages cannot silently lose entries"
            )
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

    def chroma_get_catalog_page(collection_name: str,
                                include_kinds: list[str] | None = None,
                                limit: int = 80, offset: int = 0) -> str:
        """Read a compact page of real catalog IDs and matching semantics.

        The compact keys are: id=catalog_id, k=kind, n=name, d=QL
        description, c=MetaOp category, r=MetaOp implementation role, and
        v=MetaOp validation claim. Source locators are intentionally omitted;
        resolve only selected IDs with chroma_resolve_catalog_entries.
        """
        limiter.consume("chroma_get_catalog_page")
        if catalog_mode == 'two-stage':
            if collection_name not in catalogs or include_kinds not in (None, ['metaop']):
                raise ValueError('Only the configured MetaOp catalog is enabled')
            include_kinds = ['metaop']
        if limit < 1 or limit > 80:
            raise ValueError("Catalog page limit must be between 1 and 80")
        if offset < 0:
            raise ValueError("Catalog page offset must be non-negative")
        kinds = sorted(set(include_kinds or ("ql", "metaop")))
        if not kinds or any(kind not in ("ql", "metaop") for kind in kinds):
            raise ValueError("include_kinds must contain only 'ql' and/or 'metaop'")
        where = {"type": "catalog_entry"}
        if len(kinds) == 1:
            where = {"$and": [where, {"kind": kinds[0]}]}
        result = collection(collection_name).get(
            where=where, limit=limit, offset=offset, include=["metadatas"])
        entries = []
        for metadata in result.get("metadatas") or []:
            if metadata.get("kind") not in kinds:
                continue
            if catalog_mode == "two-stage":
                entries.append(dict(id=metadata.get('catalog_id'), k=metadata['kind'],
                                    n=metadata.get('name'), d=metadata.get('description')))
            elif metadata.get("kind") == "ql":
                entries.append({
                    "id": metadata.get("catalog_id"),
                    "k": "ql",
                    "n": metadata.get("name"),
                    "d": metadata.get("description"),
                })
            else:
                entries.append({
                    "id": metadata.get("catalog_id"),
                    "k": "metaop",
                    "n": metadata.get("name"),
                    "c": metadata.get("category"),
                    "r": metadata.get("implementation_role"),
                    "v": metadata.get("validation_claim"),
                })
        if catalog_mode == 'two-stage':
            while len(entries) > 1 and len(json.dumps(entries, ensure_ascii=False).encode()) > 18000:
                entries.pop()
        complete = len(result.get("ids") or []) < limit and len(entries) == len(result.get('ids') or [])
        payload = {
            "entries": entries,
            "offset": offset,
            "next_offset": None if complete else offset + len(entries),
            "pagination_complete": complete,
        }
        # Returning compact JSON text avoids FastMCP pretty-printing enough
        # whitespace to push a 100-entry page over Pi's tool-output limit.
        return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))

    def chroma_resolve_catalog_entries(collection_name: str,
                                       catalog_ids: list[str]) -> str:
        """Resolve selected catalog IDs to exact source collection/document IDs."""
        limiter.consume("chroma_resolve_catalog_entries")
        requested = list(dict.fromkeys(catalog_ids))
        if catalog_mode == 'two-stage':
            if collection_name not in catalogs or not 1 <= len(requested) <= 5:
                raise ValueError('Use the enabled catalog and 1-5 IDs per request')
            rows = collection(collection_name).get(where={'$and': [
                {'type': 'catalog_entry'}, {'kind':'metaop'}, {'catalog_id': {'$in': requested}}]},
                include=['documents', 'metadatas'])
            found = {m['catalog_id']: dict(m, metadata=m, document=d, id=i)
                     for m, d, i in zip(rows['metadatas'], rows['documents'], rows['ids'])}
            return json.dumps(dict(resolved=[found[k] for k in requested if k in found],
                                   missing_catalog_ids=[k for k in requested if k not in found]), ensure_ascii=False)
        if not requested or len(requested) > 100:
            raise ValueError("catalog_ids must contain between 1 and 100 IDs")
        result = collection(collection_name).get(
            where={"$and": [
                {"type": "catalog_entry"},
                {"catalog_id": {"$in": requested}},
            ]},
            include=["metadatas"],
        )
        by_id = {
            metadata.get("catalog_id"): metadata
            for metadata in result.get("metadatas") or []
        }
        resolved = []
        for catalog_id in requested:
            metadata = by_id.get(catalog_id)
            if metadata is None:
                continue
            resolved.append({
                "catalog_id": catalog_id,
                "kind": metadata.get("kind"),
                "name": metadata.get("name"),
                "collection_name": metadata.get("collection_name"),
                "document_id": metadata.get("document_id"),
            })
        payload = {
            "resolved": resolved,
            "missing_catalog_ids": [value for value in requested if value not in by_id],
        }
        return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))

    def chroma_get_catalog_page_full(collection_name: str,
                                     include_kinds: list[str] | None = None,
                                     limit: int = 10, offset: int = 0) -> str:
        """Read one full-fidelity catalog page without removing entry fields.

        Ten entries is the measured safe maximum for the current 770-entry
        Python catalog: the largest compactly serialized page is 18,742 UTF-8
        bytes, below Pi's 20,480-byte tool-result boundary.
        """
        limiter.consume("chroma_get_catalog_page_full")
        if limit < 1 or limit > 10:
            raise ValueError("Full catalog page limit must be between 1 and 10")
        if offset < 0:
            raise ValueError("Catalog page offset must be non-negative")
        kinds = sorted(set(include_kinds or ("ql", "metaop")))
        if not kinds or any(kind not in ("ql", "metaop") for kind in kinds):
            raise ValueError("include_kinds must contain only 'ql' and/or 'metaop'")
        where = {"type": "catalog_entry"}
        if len(kinds) == 1:
            where = {"$and": [where, {"kind": kinds[0]}]}
        # One-entry lookahead gives an exact completion signal even when the
        # result count is an exact multiple of the page size.
        result = collection(collection_name).get(
            where=where, limit=limit + 1, offset=offset,
            include=["documents", "metadatas"])
        has_more = len(result.get("ids") or []) > limit
        page = {
            key: value[:limit] if isinstance(value, list) else value
            for key, value in result.items()
        }
        page.update({
            "offset": offset,
            "next_offset": offset + limit if has_more else None,
            "pagination_complete": not has_more,
        })
        # Only insignificant JSON whitespace is removed. Unlike compact mode,
        # IDs, documents and every metadata field are retained.
        return json.dumps(page, ensure_ascii=False, separators=(",", ":"))

    if catalog_mode == 'two-stage' and not catalogs:
        return server
    if catalog_mode in ("compact", "two-stage"):
        server.tool(annotations=read_only)(chroma_get_catalog_page)
        server.tool(annotations=read_only)(chroma_resolve_catalog_entries)
    else:
        server.tool(annotations=read_only)(chroma_get_catalog_page_full)

    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-calls", type=int, default=50)
    parser.add_argument("--allow", nargs="+", required=True)
    parser.add_argument("--library-only", nargs="*", default=[])
    parser.add_argument("--catalog-mode", choices=("full", "compact", "two-stage"),
                        default="compact")
    parser.add_argument("--catalog-collection", action="append", default=[])
    args = parser.parse_args()
    create_server(
        get_chroma_client(), args.allow, args.library_only, max_calls=args.max_calls,
        catalog_mode=args.catalog_mode, catalog_collections=args.catalog_collection,
    ).run(transport="stdio")


if __name__ == "__main__":
    main()
