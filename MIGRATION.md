# Migration notes

This repository stores source code, small dataset fixtures/task descriptions,
MetaOp implementations and catalog metadata. It does not include a complete
runtime environment.

## Restore on another computer

### Knowledge snapshot: knowledge-2026-11-16

Download the assets from the repository's GitHub Release `knowledge-2026-11-16`.
The two `chroma-*-2026-11-16.zip` files contain complete database directories,
including SQLite and vector indexes. `knowledge-sources-2026-11-16.zip` is an
optional archive of extracted documents and fetch reports for both languages.
`snapshot-manifest.json` records per-file hashes, collection counts and the
Chroma version; `SHA256SUMS.txt` provides archive checksums.

1. Stop experiments and any Chroma server before replacing database folders.
2. Pull this release's code and catalog changes. Install `chromadb==1.5.9` in
   the destination Python environment (the version used to create this snapshot).
3. Verify the downloaded archive hashes against `SHA256SUMS.txt`. Move existing
   `knowledge_base/chroma_db` and `knowledge_base/chroma_db_java` to backup
   locations, then extract both ZIPs into the repository root. Do not merge old
   database/index files with a new snapshot, or copy only `chroma.sqlite3`.
4. For local access, clear `CHROMA_HOST` and set `CHROMA_DB_PATH` to the desired
   database's absolute path. Both languages intentionally use the same collection
   names. Compare `list_collections()` / collection counts with the manifest.
5. The existing Docker Compose file specifies Chroma 1.3.5. That older server is
   not the validated restore environment for this 1.5.9 snapshot; use the local
   1.5.9 environment for verification before configuring a matching server.

The Java snapshot includes the successfully retried API page. Two blank
`DeadCodeCustomizations.qll` files were not ingested. The original Java run also
flagged 286 short extracted bodies for review; these records remain in the DB.
No Java MetaOps are included. The snapshot does not install Java support into
the Python-only experiment/data-preparation pipeline.

1. Clone the repository and copy `.env.example` to `.env`; supply your own keys.
2. Install Python 3.11 and dependencies from `scripts/requirements-pilot.txt`.
   `environment.yml` is an older Linux-specific environment specification.
3. Install the required CodeQL runtime and packs; see `scripts/README_linux_codeql.md`.
4. In `tools/codeql-lsp-mcp`, run `npm ci` and `npm run build`.
5. Transfer `knowledge_base/chroma_db` and any required experimental results
   separately, with services stopped while copying the database. Alternatively,
   rebuild knowledge collections using the scripts and their documentation.
6. Rebuild CodeQL dataset databases using `scripts/build_codeql_dbs.py` (see
   `scripts/README.md`), or transfer the existing databases separately.

Ignored local material includes `.env`, `.codex`, `.runtime`, `codeql_runtime`,
`output`, `outputs`, dataset databases, fetched knowledge documents and reports.
Catalog collection IDs refer to the original Chroma database; rebuild the catalog
if you rebuild the collections. Example absolute paths in documentation must be
adapted to your checkout. The root `qlpack.yml` declares Java while the retained
example query uses Python; use the appropriate Python query pack for that query.

The RAG audit scripts analyze historical batches under `output/history` and need
those separately transferred experiment files.

## Vendored MCP tool

`tools/codeql-lsp-mcp` comes from https://github.com/neuralprogram/codeql-lsp-mcp
at upstream commit `a33ea82bba156dc8352a0ecd85baff34cbb950ed`, with local changes.
Its license and integration notes are included. Its original Git metadata was
preserved locally in `outputs/git_metadata_backup/codeql-lsp-mcp.git`, excluded
from this repository. Source files are committed directly, not as a submodule.
