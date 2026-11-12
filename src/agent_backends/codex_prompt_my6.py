"""CodeQL prompts for No RAG, Atomic RAG and Whole RAG experiments.

MetaOp and CodeQL MCP behavior is controlled through prompt parameters.
Only RAG modes retrieve external knowledge. Phase 1 remains in the workflow.
"""

import os
from pathlib import Path

try:
    from .prompt_helpers_my6 import (
        phase2_no_rag_expected_output,
        phase2_rag_expected_output,
        analysis_technique_examples,
        ql_metaop_matching_examples,
        qll_retrieval_examples,
        query_skeleton,
        dataflow_query_skeleton_detailed,
        phase3_expected_output,
        refinement_expected_output,
        codeql_compile_guidance,
    )
except ImportError:
    from prompt_helpers_my6 import (
        phase2_no_rag_expected_output,
        phase2_rag_expected_output,
        analysis_technique_examples,
        ql_metaop_matching_examples,
        qll_retrieval_examples,
        query_skeleton,
        dataflow_query_skeleton_detailed,
        phase3_expected_output,
        refinement_expected_output,
        codeql_compile_guidance,
    )


def metaop_policy(include_metaops: bool) -> str:
    if include_metaops:
        return ""
    return ("## Experiment constraint\n"
            "MetaOp knowledge is excluded. Do not retrieve or reuse MetaOp entries, "
            "mixed catalogs, local MetaOp files, or other experiments' outputs. "
            "Use only configured QL, QLL and documentation sources, plus a QL-only "
            "catalog when one is supplied.\n\n")


def _value(task, *keys, default=""):
    for key in keys:
        value = task.get(key) if isinstance(task, dict) else getattr(task, key, None)
        if value is not None and value != "":
            return value
    return default


def _task_context(task) -> str:
    return (f"Rule ID: {_value(task, 'rule_id', default='unspecified')}\n"
            f"Language: {_value(task, 'language', default='python')}\n"
            f"Description: {_value(task, 'description', default='unspecified')}")


def _ql_path(task, iteration: int) -> str:
    working_dir = os.path.abspath(_value(task, "working_dir", default="."))
    return os.path.join(
        working_dir,
        f"{_value(task, 'rule_id', default='rule')}-query-iter-{iteration}.ql",
    )


def _phase2_header(task) -> str:
    return f"""# Phase 2: CodeQL Query Planning

## Objective
Produce a CodeQL query implementation plan preserving the rule's semantics.
Do not generate QL code; API lookup and implementation belong to Phase 3.

## Input Data
{_task_context(task)}

## Analysis Task
"""


def phase2_document_retrieval(
    guides_collection: str = "codeql_language_guides",
    reference_collection: str = "codeql_ql_reference",
    whole_rule: bool = False,
) -> str:
    """Shared background retrieval for both RAG modes; no QLL lookup here."""
    topic_query = "<rule-specific AST, control-flow, or data-flow topic>"
    concept_query = "<rule-specific QL concept>"
    search_instruction = (
        "Generate one or more natural-language search terms from the rule and analysis questions. "
        "You may refine terms based on retrieved evidence while preserving the rule's meaning. "
        "No complete capability catalog is provided; do not perform catalog-guided matching."
        if whole_rule else "Use Chroma MCP semantic search as needed, with rule-specific search terms:"
    )
    docs = f"""1. CodeQL language guides (`{guides_collection}`): Python CodeQL analysis guides.
   `chroma_query_documents(collection_name="{guides_collection}", query_texts=["{topic_query}"], n_results=3)`
2. QL reference (`{reference_collection}`): QL language syntax and concepts.
   `chroma_query_documents(collection_name="{reference_collection}", query_texts=["{concept_query}"], n_results=2)`
"""
    return f"""### Step 1: Analysis Knowledge Retrieval
{search_instruction}
{docs}Search only relevant collections. These examples show the intended tool calls;
replace angle-bracket placeholders with actual queries. Do not assume any
collection exists until the workflow confirms its configuration.
Collection names are supplied by the workflow. Do not call collection or MCP
resource listing tools; use only `chroma_query_documents` and
`chroma_get_documents` for Chroma retrieval.
Do not search QLL classes or APIs in Phase 2.
"""


def phase3_knowledge_sources(
    guides_collection: str = "codeql_language_guides",
    reference_collection: str = "codeql_ql_reference",
    python_stdlib_collection: str = "codeql_python_stdlib",
    local_queries_collection: str = "codeql_local_queries",
    qll_collection: str = "",
    metaop_collection: str = "",
    catalog_name: str = "",
    heading: str = "### Knowledge Sources (use only those required)", include_metaops: bool = True, use_codeql_mcp: bool = False,
    allow_supplementary_retrieval: bool = True) -> str:
    """Seven logical knowledge sources; the QL/QLL split may share one Chroma collection."""
    knowledge_kind = "QL / MetaOp" if include_metaops else "QL"
    metaop_source_description = (
        f"- MetaOp implementation collection `{metaop_collection}`: reusable operations."
        if include_metaops and metaop_collection
        else ""
    )
    qll_source = qll_collection or local_queries_collection
    qll_filter = " with metadata `type=library`" if not qll_collection else ""
    catalog_source = (f"- `{catalog_name if include_metaops else 'QL-only catalog'}`: complete {knowledge_kind} capability index.\n"
                      if catalog_name else "")
    retrieval_policy = (
        f"missing detection composition/reusable pattern with known APIs -> {knowledge_kind}."
        if allow_supplementary_retrieval else
        f"Use only the {knowledge_kind} entries selected in Phase 2.\n"
        "Read their full implementations by exact ID or source path.\n"
        f"Do not discover additional {knowledge_kind} entries in this phase.\n"
        "For implementation questions, consult API documentation, QLL,\n"
        "language guides and the QL reference as needed."
    )
    return f"""{heading.replace('QL / MetaOp', knowledge_kind)}
- `{guides_collection}`: Python CodeQL language and analysis guides.
- `{reference_collection}`: QL syntax, type system and query language reference.
- `{python_stdlib_collection}`: CodeQL Python standard-library API documentation (verify collection exists).
- `{local_queries_collection}` with metadata `type=query`: local .ql queries.
- `{qll_source}`{qll_filter}: local .qll library files.
{metaop_source_description}
{catalog_source}The listed items are logical knowledge sources, not necessarily distinct Chroma collections.
Use exact IDs/paths to fetch selected implementations; vector similarity is not exact lookup.
Retrieval decision: uncertain API usage -> API docs, then QLL if needed;
{retrieval_policy}
Do not search when existing verified evidence is sufficient.
{'Use CodeQL MCP for query development. Use Chroma only for knowledge retrieval.' if use_codeql_mcp else 'Do not use CodeQL LSP. Use Chroma only for knowledge retrieval.'}
Collection names are supplied by the workflow. Do not call collection or MCP
resource listing tools; use only `chroma_query_documents` and
`chroma_get_documents` for Chroma retrieval.
For implementation guidance when needed:
`chroma_query_documents(collection_name="{guides_collection}", query_texts=["<implementation pattern>"], n_results=3)`
For syntax questions when needed:
`chroma_query_documents(collection_name="{reference_collection}", query_texts=["<QL syntax or typing question>"], n_results=2)`
For API questions, query classes, predicates, parameters, return types and usage:
`chroma_query_documents(collection_name="{python_stdlib_collection}", query_texts=["<candidate class, predicate or method meaning>"], n_results=2)`
"""


def phase2_rule_analysis(use_rag: bool = False) -> str:
    reusable_knowledge = (
        "5. Reusable Knowledge: summarize the selected entries' support and gaps "
        "using the output format below.\n"
        if use_rag else ""
    )
    return f"""Using the rule and available evidence:
1. Rule Understanding: state the detection objective and required analysis
   techniques (one or more), with a brief reason for choosing them.
2. Detection Logic: describe the complete decision logic coherently, explaining
   how conditions combine, how entities relate, what is excluded, and which code
   element should carry the alert. Derive that element from rule semantics,
   not dataset labels or specific sample line numbers.
3. Data-flow Model: identify Source, Sink, Sanitizer / Barrier and additional
   flow steps only when applicable; otherwise write Not applicable.
4. Query Structure: choose `path-problem` only when the query must report a
   source-to-sink path; otherwise choose `problem`, including data-flow queries
   without path reporting.
{reusable_knowledge}

{analysis_technique_examples()}
"""


def phase2_no_rag(task) -> str:
    return (_phase2_header(task) + """### Step 1: Rule Analysis and Planning
Understand the original rule and propose a concise implementation plan using
your own knowledge. Do not retrieve external knowledge.

""" + phase2_no_rag_expected_output())


def phase2_with_rag_atomic(
    task,
    guides_collection: str = "codeql_language_guides",
    reference_collection: str = "codeql_ql_reference",
    catalog_collection: str = "codeql_ql_metaop_catalog",
    include_metaops: bool = True) -> str:
    knowledge_kind = "QL / MetaOp" if include_metaops else "QL"
    catalog_filter = ('{"type": "catalog_entry"}' if include_metaops else
                      '{"$and": [{"type": "catalog_entry"}, {"kind": "ql"}]}')
    return (metaop_policy(include_metaops) + _phase2_header(task)
            + phase2_document_retrieval(guides_collection, reference_collection)
            + f"""### Step 2: Catalog-Guided Operation Decomposition and Matching
Decompose every requirement in the complete rule into the smallest capabilities
needed for detection, while preserving required relationships between them.
Use the COMPLETE {knowledge_kind} catalog to identify which capabilities have reusable
implementations; retain capabilities absent from the catalog as unmatched needs.
For every capability, match only actual catalog {knowledge_kind} IDs or names and
record any remaining QLL / API need. Do not invent a catalog entry merely to
cover a requirement.
Select entries from the catalog here; reading and verifying their full {knowledge_kind}
implementations belongs to Phase 3.

## {knowledge_kind} Catalog: `{catalog_collection}`
The catalog provides IDs, names and capability descriptions; it is not a QLL API index.
Read the complete enabled catalog through Chroma `get`, in pages of 100, before
matching capabilities. Start at offset 0 and increase the offset by 100 until
an empty page is returned. Do not call collection-listing tools:
`chroma_get_documents(collection_name="{catalog_collection}", where={catalog_filter}, limit=100, offset=0)`
Use only entries actually returned by these calls. Do not infer or invent IDs.

{ql_metaop_matching_examples(include_metaops=include_metaops)}
### Step 3: Coverage Check
Assess coverage of the original rule based on the catalog descriptions.
Treat this as provisional support; verify actual implementation behavior in Phase 3.
Do not force a match; requirements unsupported by the catalog remain uncovered.

### Step 4: Rule Analysis and Planning
"""
            + phase2_rule_analysis(use_rag=True) + phase2_rag_expected_output(atomic=True, include_metaops=include_metaops))


def phase2_with_rag_whole(
    task,
    guides_collection: str = "codeql_language_guides",
    reference_collection: str = "codeql_ql_reference",
    local_queries_collection: str = "codeql_local_queries",
    metaop_collection: str = "", include_metaops: bool = True) -> str:
    knowledge_kind = "QL / MetaOp" if include_metaops else "QL"
    metaop_retrieval = (f'''The configured MetaOp collection `{metaop_collection}` stores reusable capabilities.
Search it only if accessible, using rule-derived natural-language queries:
`chroma_query_documents(collection_name="{metaop_collection}", query_texts=["<rule-derived natural-language query>"], n_results=3)`
''' if include_metaops and metaop_collection else
                        "")
    return (metaop_policy(include_metaops) + _phase2_header(task)
            + phase2_document_retrieval(guides_collection, reference_collection, whole_rule=True)
            + f"""### Step 2: Natural-Language {knowledge_kind} Retrieval
Generate one or more natural-language queries from the original rule to search
the configured {knowledge_kind} collections. Queries may use alternative wording
or target complementary rule-level aspects, and may be refined using retrieval
results while preserving the original rule's meaning. Do not turn the rule into a
list of atomic reusable operations or match individual operations against a catalog.
No complete {knowledge_kind} catalog is provided; do not perform catalog-guided matching.
The calls below show one query; query_texts may contain multiple search strings:
`chroma_query_documents(collection_name="{local_queries_collection}", query_texts=["<rule-derived natural-language query>"], n_results=3, where={{"type": "query"}})`
{metaop_retrieval}

### Step 3: Coverage Check
Check whether retrieved entries jointly cover the original rule.
Similarity is not coverage.

### Step 4: Rule Analysis and Planning
"""
            + phase2_rule_analysis(use_rag=True) + phase2_rag_expected_output(include_metaops=include_metaops))


def _phase3_header(task, phase2_output: str, ast_output: str,
                   include_ast: bool = True, include_structure_guidance: bool = True) -> str:
    structure_guidance = (
        "Choose `@kind problem` or `@kind path-problem` according to the analysis.\n"
        if include_structure_guidance else ""
    )
    ast_section = (f"""## Phase 1 AST Results
{ast_output or 'Not provided'}

""" if include_ast else "")
    return f"""# Phase 3: CodeQL Query Generation

## Objective
Write a complete CodeQL query implementing the original rule and Phase 2 plan.

## Input Data
{_task_context(task)}

## Phase 2 Plan
{phase2_output or 'Not provided'}

{ast_section}
## Analysis Task
Preserve detection conditions, relationships, exclusions and expected behavior.
{structure_guidance}"""


def _exact_reuse(
    metaop_collection: str = "",
    heading: str = "#### Reuse Selected QL / MetaOp Sources", include_metaops: bool = True) -> str:
    knowledge_kind = "QL / MetaOp" if include_metaops else "QL"
    metaop_hint = (f"MetaOp sources: use actual IDs in `{metaop_collection}` or their source files."
                   if include_metaops and metaop_collection else ("Use existing exact MetaOp source paths if available." if include_metaops else ""))
    return f"""{heading.replace('QL / MetaOp', knowledge_kind)}
Use the {knowledge_kind} entries selected in Phase 2. Reuse any full sources
already retrieved and verified. For selected entries whose full sources have not
been inspected, fetch them using their actual `collection_name` plus `document_id`,
or their `source_path` when no Chroma document is available.
For Chroma-backed entries, call:
`chroma_get_documents(collection_name="<entry_collection_name>", ids=["<entry_document_id>"])`
QL documents are marked with metadata `type=query` in the current dataset.
{metaop_hint}
Verify their language and actual semantics before reusing any code.
If an item is missing, record it; never substitute a similarly named item.
Do not assume a filename equals a Chroma document ID; resolve it using existing metadata or files.
If neither a valid document_id nor an accessible source_path can be resolved,
mark that source unresolved; do not claim its implementation was verified.
"""


def supplementary_ql_metaop_retrieval(
    ql_collection: str = "codeql_local_queries",
    metaop_collection: str = "",
    heading: str = "#### Supplementary QL / MetaOp Retrieval (only when needed)", include_metaops: bool = True) -> str:
    """Optional discovery for an unresolved detection capability, not API signatures."""
    knowledge_kind = "QL / MetaOp" if include_metaops else "QL"
    metaop_search = (
        f'\nMetaOp implementations:\n`chroma_query_documents(collection_name="{metaop_collection}", '
        'query_texts=["<unresolved detection capability or implementation pattern>"], n_results=3)`'
        if include_metaops and metaop_collection else ""
    )
    return f"""{heading.replace('QL / MetaOp', knowledge_kind)}
Reuse Phase 2 selections and verified evidence first. Search only when an
unresolved detection condition, relationship, or reusable implementation pattern
remains (including gaps revealed by feedback). Known-API composition gaps may
be searched directly; API uncertainties follow the API/QLL route instead.
QL query examples:
`chroma_query_documents(collection_name="{ql_collection}", query_texts=["<unresolved detection pattern>"], n_results=3, where={{"type": "query"}})`{metaop_search}
Use queries specific to the gap. Verify each candidate's actual semantics,
relationships and exclusions before reuse; preserve exact IDs/paths. Do not
repeat searches without a new need. Whole may search without a catalog;
Atomic relies on Phase 2 capability mappings, not an assumed full catalog.
"""


def _qll_lookup(qll_collection: str, local_queries_collection: str = "codeql_local_queries") -> str:
    collection = qll_collection or local_queries_collection
    qll_query = "<specific API or implementation need>"
    shared_collection = not qll_collection
    metadata_note = ("The shared local collection stores whole `.qll` files with metadata `type=library`."
                     if shared_collection else
                     "This separately configured QLL collection must have its document schema and metadata checked before filtering or assuming whole-file storage.")
    metadata_filter = ', where={"type": "library"}' if shared_collection else ""
    return f"""Supplement QLL only for unresolved API semantics, definitions, inheritance,
imports or implementation details; skip when API documentation suffices.
Search `{collection}` via Chroma.
{metadata_note}
Use search terms describing the specific API or implementation need:
`chroma_query_documents(collection_name="{collection}", query_texts=["{qll_query}"], n_results=3{metadata_filter})`
When a known QLL document ID is returned, read it exactly:
`chroma_get_documents(collection_name="{collection}", ids=["<exact_QLL_document_id>"])`
Within the returned QLL files, locate relevant classes, predicates, inherited members and
related modules. Confirm signatures, receiver/return types, imports, visible
names and source references. Refine only if the question remains unresolved.
"""



def codeql_mcp_initial_guidance(query_path: str) -> str:
    """CodeQL MCP guidance for the initial Phase 3 query."""
    uri = Path(query_path).resolve().as_uri()
    return f"""
### CRITICAL: Initial CodeQL Development and Syntax Check

Query file: `{query_path}`
CodeQL MCP file URI: `{uri}`

Use CodeQL MCP throughout query development, starting with the initial skeleton:

1. **CREATE AND SAVE THE QUERY FILE**
   - Write the initial query skeleton to `{query_path}` using an available
     file-writing tool.
   - Do not rely on an LSP operation to save the file.

2. **OPEN THE QUERY WITH CODEQL LSP**
   - **MANDATORY**: Call `codeql_open_file` with:
     - `file_uri="{uri}"`
     - `content=<the full current file text, initially the query skeleton>`
   - Use `codeql_update_file` only after the document has been opened and
     its in-memory content needs to be synchronized with a revised query.

3. **USE MCP WHILE WRITING THE QUERY**
   - Use `codeql_hover` when types or predicate signatures are uncertain.
   - Use `codeql_complete` when writing complex expressions.
   - Use `codeql_definition` for library definitions and `codeql_references`
     for existing uses when needed.
   - Tool line and character positions are zero-based.
   - **MANDATORY**: After completing each predicate, save the current file,
     synchronize its full text with `codeql_update_file`, then call
     `codeql_diagnostics(file_uri="{uri}")`.

4. **FIX PROBLEMS DURING DEVELOPMENT**
   - Distinguish diagnostics caused by unfinished code from actual API,
     type or syntax errors; continue implementing required logic.
   - Fix actual errors, save the file, synchronize the full revised text
     with `codeql_update_file`, and run `codeql_diagnostics` again.
   - Use hover, completion and library evidence to resolve problems as
     they arise rather than waiting until the whole query is written.

5. **CHECK THE COMPLETE QUERY**
   - **MANDATORY**: Once the query is complete, synchronize its full text
     and call `codeql_diagnostics` for a final check.
   - After each fix, save, synchronize and re-run diagnostics.
   - Continue until no known LSP error remains, or until the remaining
     diagnostic cannot be resolved with the available evidence.
   - Do not omit or simplify required detection logic merely to silence
     diagnostics.

6. **FORMAT AND SAVE**
   - **MANDATORY**: Call `codeql_format`.
   - Apply the returned edits to the complete query.
   - Synchronize the formatted content with `codeql_update_file`.
   - Save the final complete query to `{query_path}` using a file-writing
     tool.

### Knowledge Retrieval During Development

For missing implementation evidence, follow the knowledge-source and retrieval
instructions earlier in this prompt. Do not call collection-listing or MCP-resource-
listing tools. Read only the QL / MetaOp implementations selected in Phase 2;
do not discover additional entries. Consult API documentation, QLL, guides and
the QL reference as needed. Chroma provides implementation evidence; CodeQL MCP
assists development and checks the current query.

### Key Principles

- Use MCP while developing predicates, then check the complete query.
- The outer workflow still performs authoritative CodeQL compilation,
  execution and evaluation.
- CodeQL LSP maintains an in-memory document; it does not persist the final
  `.ql` file.
- Always save the final query to disk after all LSP updates and formatting.
- Do not finish until `{query_path}` contains the complete query and the
  response reports its path using the required `QUERY_FILE_PATH` format.
"""


def codeql_mcp_refinement_guidance(query_path: str) -> str:
    """CodeQL MCP guidance for Phase 3 refinement iterations."""
    uri = Path(query_path).resolve().as_uri()
    return f"""
#### Practical CodeQL Refinement Process

Revised query file: `{query_path}`
CodeQL MCP file URI: `{uri}`

1. **COMPLETE AND SAVE THE REVISION**
   - First complete the revised query required by the retry steps above.
   - Write it to `{query_path}` using an available file-writing tool.

2. **VALIDATE WITH CODEQL LSP WHEN USEFUL**
   - Open the current complete query with `codeql_open_file`, passing:
     - `file_uri="{uri}"`
     - `content=<the complete revised query text>`
   - If the document is already open, synchronize revisions with
     `codeql_update_file`.
   - Use `codeql_diagnostics` to inspect errors and warnings.
   - When help is needed:
     - Use `codeql_hover` for types and method signatures.
     - Use `codeql_complete` for available members and syntax.
     - Use `codeql_definition` for CodeQL library classes, predicates and
       methods, not imports, keywords or local variables.
     - Use `codeql_references` when examples of a library symbol help.
   - Tool line and character positions are zero-based.

3. **SAVE THE FINAL QUERY**
   - LSP operations only update the in-memory document.
   - If LSP changes were made, synchronize the complete final content and
     save it again to `{query_path}` using a file-writing tool.
   - Apply `codeql_format` when helpful, then persist the returned edits.
   - The query file on disk is the artifact evaluated by the outer workflow.

### Key Principles

- Complete the query first; validate second.
- Use CodeQL MCP tools when they provide useful evidence, not as mandatory
  checkpoints that prevent completion.
- Do not ignore actual diagnostics, but do not get stuck repeatedly checking
  an incomplete query.
- Follow the knowledge-source instructions above for any missing evidence;
  do not call collection-listing or MCP-resource-listing tools.
- CodeQL MCP assists development; the outer workflow performs authoritative
  compilation, execution and evaluation.
- Before finishing, ensure `{query_path}` contains the complete revised query
  and report it using the required `QUERY_FILE_PATH` format.
"""

def phase3_no_rag(task, phase2_output: str = "", ast_output: str = "",
                  include_dataflow_skeleton: bool = False,
                  include_ast: bool = True, use_codeql_compile_mcp: bool = False) -> str:
    path = _ql_path(task, 1)
    return (_phase3_header(task, phase2_output, ast_output, include_ast,
                                   include_structure_guidance=False) + """### Step 1: QL Implementation
Write a complete Python CodeQL query implementing the original rule, using
your own knowledge and the supplied context. No external QL/MetaOp/QLL
knowledge retrieval. Do not present guessed API usage as verified evidence.

""" + (codeql_compile_guidance() if use_codeql_compile_mcp else "") + "\n### Step 2: Save and Return\n" + phase3_expected_output(path))


def phase3_with_rag_atomic(task, phase2_output: str = "", ast_output: str = "",
                           qll_collection: str = "", local_queries_collection: str = "codeql_local_queries",
                           metaop_collection: str = "", python_stdlib_collection: str = "codeql_python_stdlib",
                           guides_collection: str = "codeql_language_guides",
                           reference_collection: str = "codeql_ql_reference",
                           include_dataflow_skeleton: bool = False, include_metaops: bool = True, use_codeql_mcp: bool = False, use_codeql_compile_mcp: bool = False) -> str:
    path = _ql_path(task, 1)
    return (metaop_policy(include_metaops) + _phase3_header(task, phase2_output, ast_output)
            + phase3_knowledge_sources(guides_collection, reference_collection,
                                      python_stdlib_collection, local_queries_collection,
                                      qll_collection, metaop_collection, include_metaops=include_metaops, use_codeql_mcp=use_codeql_mcp,
                                      allow_supplementary_retrieval=False)
            + "\n### Step 1: Reuse Selected Sources\n"
            + _exact_reuse(metaop_collection, include_metaops=include_metaops, heading="")
            + f"""
### Step 2: API Questions for Planned Atomic Capabilities
Use the atomic capabilities in the Phase 2 plan to identify specific implementation
questions. Consult `{python_stdlib_collection}` for unresolved API usage.
Preserve the original rule and relations between covered and missing parts.
{qll_retrieval_examples()}
### Step 3: Supplementary QLL Lookup (only if needed)
{_qll_lookup(qll_collection, local_queries_collection)}
### Step 4: Implement and Verify
Reuse verified patterns, implement remaining requirements, and write the query.
""" + (dataflow_query_skeleton_detailed()
        if include_dataflow_skeleton else query_skeleton())
        + (codeql_mcp_initial_guidance(path) if use_codeql_mcp else "")
        + (codeql_compile_guidance() if use_codeql_compile_mcp else "")
        + "\n### Step 5: Save and Return\n"
        + phase3_expected_output(path))


def phase3_with_rag_whole(task, phase2_output: str = "", ast_output: str = "",
                          qll_collection: str = "", local_queries_collection: str = "codeql_local_queries",
                           metaop_collection: str = "", python_stdlib_collection: str = "codeql_python_stdlib",
                          guides_collection: str = "codeql_language_guides",
                          reference_collection: str = "codeql_ql_reference",
                          include_dataflow_skeleton: bool = False, include_metaops: bool = True, use_codeql_mcp: bool = False, use_codeql_compile_mcp: bool = False) -> str:
    knowledge_kind = "QL / MetaOp" if include_metaops else "QL"
    path = _ql_path(task, 1)
    return (metaop_policy(include_metaops) + _phase3_header(task, phase2_output, ast_output)
            + phase3_knowledge_sources(guides_collection, reference_collection,
                                      python_stdlib_collection, local_queries_collection,
                                      qll_collection, metaop_collection, include_metaops=include_metaops, use_codeql_mcp=use_codeql_mcp,
                                      allow_supplementary_retrieval=False)
            + "\n### Step 1: Reuse Selected Sources\n"
            + _exact_reuse(metaop_collection, include_metaops=include_metaops, heading="")
            + f"""
### Step 2: Verify Required APIs
For uncertain API signatures or semantics, consult `{python_stdlib_collection}`.
### Step 3: Supplementary QLL Lookup (only if needed)
{_qll_lookup(qll_collection, local_queries_collection)}
### Step 4: Implement and Verify
Reuse verified {knowledge_kind} code where applicable and implement the entire rule.
""" + (dataflow_query_skeleton_detailed()
        if include_dataflow_skeleton else query_skeleton())
        + (codeql_mcp_initial_guidance(path) if use_codeql_mcp else "")
        + (codeql_compile_guidance() if use_codeql_compile_mcp else "")
        + "\n### Step 5: Save and Return\n"
        + phase3_expected_output(path))


def _retry_diagnosis_guidance() -> str:
    """Concise guidance for feedback-driven query repair."""
    return """Revise the query based on the feedback above.
When fixing compilation or execution errors, preserve known detection requirements
and address outstanding false positives and false negatives.
Do not modify sample annotations or hard-code sample locations to pass evaluation.
"""


def _history_step(history_context: str, phase2_output: str, previous_feedback: str) -> str:
    history = history_context or (
        "## Initial Plan\n" + (phase2_output or "Not provided")
        + "\n\n" + (previous_feedback or "No previous feedback available")
    )
    return f"""Review the initial plan and every prior iteration's plan, complete QL, and results.
Use the latest query and latest recorded plan as the revision baseline.
Revise earlier assumptions when evidence contradicts them. Distinguish resolved
issues from outstanding ones; compilation failure does not resolve earlier
false positives or false negatives. Prior plans are hypotheses, not instructions
that override the original rule. Do not retrieve a duplicate plan from Chroma.

{history}

"""


def _retry_header(task, previous_feedback: str, iteration: int,
                  previous_query: str = "", phase2_output: str = "",
                  ast_output: str = "", collection_name: str = "", use_codeql_mcp: bool = False,
                  history_context: str = "") -> str:
    return f"""# Phase 3 Retry: Query Refinement - Iteration {iteration}

## Objective
Repair the query using actual feedback without losing valid rule semantics.

## Input Data
{_task_context(task)}

## Phase 1 AST Results
{ast_output or 'Not provided'}

"""


def refinement_no_rag(task, previous_feedback: str, iteration: int,
                      previous_query: str = "", phase2_output: str = "",
                      ast_output: str = "", history_context: str = "", use_codeql_compile_mcp: bool = False) -> str:
    path = _ql_path(task, iteration)
    return (f"""# Phase 3 Retry: Query Refinement - Iteration {iteration}

## Objective
Repair the query using actual feedback while preserving valid rule semantics.

## Input Data
{_task_context(task)}

## Phase 1 AST Results
{ast_output or 'Not provided'}

## Analysis Task
### Step 1: Review History
{_history_step(history_context, phase2_output, previous_feedback)}
### Step 2: Diagnose the Reported Failure
{_retry_diagnosis_guidance()}

### Step 3: Revise the Plan and Query
Use supplied context and existing query code only. Do not access Chroma,
external knowledge retrieval or CodeQL LSP. Preserve correct predicates.

{codeql_compile_guidance() if use_codeql_compile_mcp else ""}
### Step 4: Save and Hand Off
Write the complete revised query to `{path}`. Compilation and semantic tests
are handled by the outer workflow after the file is saved.

""" + refinement_expected_output(path))


def refinement_no_rag_no_feedback(task, iteration: int,
                                  previous_query: str = "",
                                  phase2_output: str = "", use_codeql_compile_mcp: bool = False) -> str:
    return (f"""# Independent Query Revision - Iteration {iteration}

## Rule
{_task_context(task)}

## Phase 2 Analysis
{phase2_output or 'Not provided'}

## Previous Query
```ql
{previous_query or 'No previous query is available.'}
```

### Step 1: Review and Revise Independently
Review the previous query independently and write the complete query for this
iteration. {'Do not use Chroma or CodeQL LSP. Only the compile MCP described below is allowed.' if use_codeql_compile_mcp else 'Do not use Chroma or CodeQL MCP.'} Do not read workflow-generated AST,
compilation, execution, evaluation, SARIF, CSV, or feedback files.

""" + (codeql_compile_guidance() if use_codeql_compile_mcp else "") + "\n### Step 2: Save and Return\n" + refinement_expected_output(_ql_path(task, iteration)))


def refinement_with_rag_atomic(task, previous_feedback: str, iteration: int,
                               previous_query: str = "", phase2_output: str = "",
                               ast_output: str = "", qll_collection: str = "",
                               local_queries_collection: str = "codeql_local_queries",
                               metaop_collection: str = "",
                               python_stdlib_collection: str = "codeql_python_stdlib",
                               guides_collection: str = "codeql_language_guides",
                               reference_collection: str = "codeql_ql_reference",
                               catalog_collection: str = "codeql_ql_metaop_catalog",
                               *, collection_name: str = "", history_context: str = "",
                               enable_catalog_rematch: bool = False, include_metaops: bool = True, use_codeql_mcp: bool = False, use_codeql_compile_mcp: bool = False) -> str:
    knowledge_kind = "QL / MetaOp" if include_metaops else "QL"
    catalog_filter = ('{"type": "catalog_entry"}' if include_metaops else
                      '{"$and": [{"type": "catalog_entry"}, {"kind": "ql"}]}')
    rematch = (f"""
#### {knowledge_kind} Catalog Rematch
Re-read the enabled catalog through Chroma in pages of 100, increasing `offset`
until an empty page is returned:
`chroma_get_documents(collection_name="{catalog_collection}", where={catalog_filter}, limit=100, offset=0)`
Use only returned catalog entries; do not call collection-listing tools.
""" if enable_catalog_rematch else "")
    return (metaop_policy(include_metaops) + _retry_header(task, previous_feedback, iteration, previous_query, phase2_output, ast_output,
                          collection_name=collection_name, use_codeql_mcp=use_codeql_mcp, history_context=history_context)
            + f"""## Analysis Task
### Step 1: Review History
{_history_step(history_context, phase2_output, previous_feedback)}
### Step 2: Diagnose and Revise the Plan
{_retry_diagnosis_guidance()}
### Step 3: Retrieve Missing Evidence
Reuse already verified evidence and follow the mode-specific retrieval guidance below.
{'Use Chroma for missing evidence only; use CodeQL MCP for query development.' if use_codeql_mcp else 'Use Chroma for missing evidence only; do not use CodeQL LSP.'}
"""
            + phase3_knowledge_sources(guides_collection, reference_collection,
                                      python_stdlib_collection, local_queries_collection,
                                      qll_collection, metaop_collection,
                                      catalog_collection if enable_catalog_rematch else "",
                                      include_metaops=include_metaops, heading="#### Knowledge Sources (use only those required)", use_codeql_mcp=use_codeql_mcp)
            + rematch
            + _exact_reuse(metaop_collection,
                           include_metaops=include_metaops, heading="#### Reuse Selected QL / MetaOp Sources")
            + f"""#### API / QLL Verification
For missing or incorrect API evidence, use the affected atomic capability
and feedback to formulate a specific API question. Search `{python_stdlib_collection}`
for API uncertainty; supplement with QLL only as needed below.
Use this API-first procedure: formulate a specific question from the affected
capability and feedback, consult API documentation first, and use QLL only when
the API evidence is insufficient.
{_qll_lookup(qll_collection, local_queries_collection)}
Do not re-run unrelated searches or resubmit unchanged evidence.
""" + supplementary_ql_metaop_retrieval(
                local_queries_collection, metaop_collection,
                include_metaops=include_metaops, heading="#### Supplementary QL / MetaOp Retrieval (only when needed)")
        + """
### Step 4: Implement and Verify
Preserve correct predicates and write the complete revised plan and query.
""" + (codeql_mcp_refinement_guidance(_ql_path(task, iteration)) if use_codeql_mcp else "")
        + (codeql_compile_guidance() if use_codeql_compile_mcp else "")
        + """
### Step 5: Save and Return
Compilation and semantic tests are handled by the workflow after the file is saved.
""" + refinement_expected_output(_ql_path(task, iteration)))


def refinement_with_rag_whole(task, previous_feedback: str, iteration: int,
                              previous_query: str = "", phase2_output: str = "",
                              ast_output: str = "", qll_collection: str = "",
                              local_queries_collection: str = "codeql_local_queries",
                              metaop_collection: str = "",
                              python_stdlib_collection: str = "codeql_python_stdlib",
                              guides_collection: str = "codeql_language_guides",
                              reference_collection: str = "codeql_ql_reference",
                              *, collection_name: str = "", history_context: str = "", include_metaops: bool = True, use_codeql_mcp: bool = False, use_codeql_compile_mcp: bool = False) -> str:
    return (metaop_policy(include_metaops) + _retry_header(task, previous_feedback, iteration, previous_query, phase2_output, ast_output,
                          collection_name=collection_name, use_codeql_mcp=use_codeql_mcp, history_context=history_context)
            + f"""## Analysis Task
### Step 1: Review History
{_history_step(history_context, phase2_output, previous_feedback)}
### Step 2: Diagnose and Revise the Plan
{_retry_diagnosis_guidance()}
### Step 3: Retrieve Missing Evidence
Reuse already verified evidence and follow the mode-specific retrieval guidance below.
{'Use Chroma for missing evidence only; use CodeQL MCP for query development.' if use_codeql_mcp else 'Use Chroma for missing evidence only; do not use CodeQL LSP.'}
"""
            + phase3_knowledge_sources(guides_collection, reference_collection,
                                      python_stdlib_collection, local_queries_collection,
                                      qll_collection, metaop_collection,
                                      include_metaops=include_metaops, heading="#### Knowledge Sources (use only those required)", use_codeql_mcp=use_codeql_mcp)
            + _exact_reuse(metaop_collection,
                           include_metaops=include_metaops, heading="#### Reuse Phase 2 Selected QL / MetaOp Sources")
            + f"""#### API / QLL Verification
For the specific API or implementation question identified by the feedback,
consult `{python_stdlib_collection}` when API usage is uncertain; use QLL only as needed below.
{_qll_lookup(qll_collection, local_queries_collection)}
Repair the query using feedback and verified evidence.
""" + supplementary_ql_metaop_retrieval(
                local_queries_collection, metaop_collection,
                include_metaops=include_metaops, heading="#### Supplementary QL / MetaOp Retrieval (only when needed)")
        + """
### Step 4: Implement and Verify
Preserve correct predicates and write the complete revised plan and query.
""" + (codeql_mcp_refinement_guidance(_ql_path(task, iteration)) if use_codeql_mcp else "")
        + (codeql_compile_guidance() if use_codeql_compile_mcp else "")
        + """
### Step 5: Save and Return
Compilation and semantic tests are handled by the workflow after the file is saved.
""" + refinement_expected_output(_ql_path(task, iteration)))
