# MetaOp knowledge base (408 entries)

All 408 source files reside directly in `implementations/` (no `snippets/` directory).

- 365 original `.ql` files are preserved without modification.
- 21 QL reference fragments and 22 API expressions use `.txt` extensions in the **same directory**. Their source content is preserved.
- Entries retain `artifact_type`, `implementation_role`, and `validation_claim=not_verified`; `.txt` fragments are **not** complete, verified QL queries.
- `manifest.json` provides `catalog_id`, `meta_op_id`, `source_path`, and SHA-256 for each file.
- `meta_api_db_completed.jsonl` remains unchanged.
- Run the offline check below before importing to Chroma.
- After import, the generated Catalog uses actual Chroma `document_id` values.

## Import from PowerShell

Run from the project root. The existing `myenv` environment has Python 3.11 and
Chroma installed; the system Python 3.14 does not.

```powershell
conda activate myenv
Set-Location 'D:\study\inclass\groupreport\chenwei\code_my'
# Select the existing local database explicitly (rather than an HTTP server).
$env:CHROMA_HOST = ''
$env:CHROMA_DB_PATH = Join-Path $PWD 'knowledge_base\chroma_db'
python scripts/build_knowledge_catalog.py --metaop-manifest knowledge_base/metaops/manifest.json --dry-run
python scripts/build_knowledge_catalog.py --metaop-manifest knowledge_base/metaops/manifest.json
```

The dry run reads all manifest sources without importing Chroma or writing files.
It reports outdated manifest hashes; the import records SHA-256 of the current
UTF-8 source text with normalized newlines. Descriptions and validation claims
remain those supplied by the manifest: review them when implementation semantics change.

The import requires an existing `codeql_local_queries` collection containing
`type=query` documents. It does not import a QL filesystem directory itself.
The checked local database already contains 283 queries and 753 libraries.

Outputs:

- `codeql_python_metaops`: 408 MetaOp source documents with descriptions.
- `codeql_ql_metaop_catalog`: expected 691 capability entries (283 QL + 408 MetaOps).
- `knowledge_base/catalog/ql_metaop_catalog.json`: the same complete catalog for the workflow.
- `knowledge_base/catalog/metaop_raw/`: source archives from the import.

QLL library documents are intentionally excluded from the capability catalog.
The catalog contains source collection names and document IDs for retrieving full code.
Re-running upserts the same stable IDs. Removed MetaOps are not automatically
deleted from the source collection; the expected counts assume no old extra MetaOps.
The dedicated catalog collection is synchronized to the exported source entries.
Initial embedding may download Chroma's default embedding model and require network access.

Verify counts after import:

```powershell
python -c "from src.config import get_chroma_client; c=get_chroma_client(); print('MetaOps:', c.get_collection('codeql_python_metaops').count()); print('Catalog:', c.get_collection('codeql_ql_metaop_catalog').count())"
```

Do not run `prepare_metaop_catalog_input.py` against this completed dataset: that
older converter defaults to different root-level input files and writes every
implementation as `.ql`, which does not preserve this manifest's fragment types.
Running the builder without `--metaop-manifest` or `--include-metaops` builds a
QL-only catalog. To rebuild from already imported sources, use `--include-metaops`.
