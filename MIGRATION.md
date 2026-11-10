# Migration notes

This repository stores source code, small dataset fixtures/task descriptions,
MetaOp implementations and catalog metadata. It does not include a complete
runtime environment.

## Restore on another computer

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
