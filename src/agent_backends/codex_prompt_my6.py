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


def metaop_policy(include_metaops: bool, include_ql: bool = True) -> str:
    rules = ["Use configured documentation, QLL and API sources as needed."]
    if not include_ql:
        rules.append("Do not retrieve or reuse existing QL queries or QL catalog entries.")
    if not include_metaops:
        rules.append("MetaOp knowledge is excluded from this run.")
        rules.append("Do not retrieve or reuse MetaOp implementations or MetaOp catalog entries.")
    rules.append("Do not read disabled sources or other experiments' outputs through local files.")
    return '\n'.join(rules) + '\n\n'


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
    cwe_collection: str = "",
    cve_collection: str = "",
    cve_id: str = "",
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
    docs = f"""1. CodeQL language guides (`{guides_collection}`): CodeQL analysis guides for the task language.
   `chroma_query_documents(collection_name="{guides_collection}", query_texts=["{topic_query}"], n_results=3)`
2. QL reference (`{reference_collection}`): QL language syntax and concepts.
   `chroma_query_documents(collection_name="{reference_collection}", query_texts=["{concept_query}"], n_results=2)`
"""
    cwe_docs = (f"""3. MITRE CWE knowledge (`{cwe_collection}`): general vulnerability
   mechanisms, consequences, detection concepts and mitigations. Derive the
   search query only from security behavior visible in the repair diff. Do not
   use the CVE ID, target filenames, target methods or evaluation labels.
   `chroma_query_documents(collection_name="{cwe_collection}", query_texts=["<vulnerability behavior inferred from the repair diff>"], n_results=3)`
""" if cwe_collection else "")
    cve_docs = (f"""4. Cached NIST CVE metadata (`{cve_collection}`): the local
   description, CWE labels, severity, affected software and references for this
   task. Read only the exact current record; do not use semantic CVE search or
   web search.
   `chroma_get_documents(collection_name="{cve_collection}", ids=["{cve_id}"])`
""" if cve_collection and cve_id else "")
    return f"""### Step 1: Analysis Knowledge Retrieval
{search_instruction}
{docs}{cwe_docs}{cve_docs}Search only relevant collections. These examples show the intended tool calls;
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
    allow_supplementary_retrieval: bool = True, include_ql: bool = True,
    cwe_collection: str = "", cve_collection: str = "",
    cve_id: str = "") -> str:
    """Seven logical knowledge sources; the QL/QLL split may share one Chroma collection."""
    knowledge_kind = " / ".join(name for name, enabled in (("QL", include_ql), ("MetaOp", include_metaops)) if enabled)
    metaop_source_description = (
        f"- MetaOp implementation collection `{metaop_collection}`: reusable operations."
        if include_metaops and metaop_collection
        else ""
    )
    cwe_source_description = (
        f"- `{cwe_collection}`: MITRE CWE vulnerability mechanisms and general detection concepts."
        if cwe_collection else ""
    )
    cwe_retrieval = (f"""
For an unresolved vulnerability-mechanism question, query only with behavior
inferred from the repair diff; never use the CVE ID or evaluation labels:
`chroma_query_documents(collection_name="{cwe_collection}", query_texts=["<specific vulnerability mechanism inferred from the diff>"], n_results=2)`
""" if cwe_collection else "")
    cve_source_description = (
        f"- `{cve_collection}`: cached NIST metadata for the current task `{cve_id}`."
        if cve_collection and cve_id else ""
    )
    cve_retrieval = (f"""
For task-specific vulnerability context, read only the exact cached NIST record;
do not use semantic CVE search or web search:
`chroma_get_documents(collection_name="{cve_collection}", ids=["{cve_id}"])`
""" if cve_collection and cve_id else "")
    qll_source = qll_collection or local_queries_collection
    qll_filter = " with metadata `type=library`" if not qll_collection or qll_collection == local_queries_collection else ""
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
    ql_source = f"- `{local_queries_collection}` with metadata `type=query`: local .ql queries." if include_ql else ""
    if not knowledge_kind:
        retrieval_policy = "Use API documentation and QLL; no existing QL or MetaOp implementations."
    return f"""{heading.replace('QL / MetaOp', knowledge_kind)}
- `{guides_collection}`: CodeQL language and analysis guides for the task language.
- `{reference_collection}`: QL syntax, type system and query language reference.
- `{python_stdlib_collection}`: CodeQL standard-library API documentation for the task language (verify collection exists).
{ql_source}
- `{qll_source}`{qll_filter}: local .qll library files.
{metaop_source_description}
{cwe_source_description}
{cve_source_description}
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
{cwe_retrieval}
{cve_retrieval}
"""


def phase2_rule_analysis(use_rag: bool = False, task=None) -> str:
    reusable_knowledge = (
        "5. Available Evidence: summarize the evidence actually retrieved "
        "and the unresolved questions "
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

{analysis_technique_examples(language=_value(task, "language", default="python"))}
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
    catalog_mode: str = "compact",
    include_metaops: bool = True,
    cwe_collection: str = "", cve_collection: str = "",
    local_queries_collection: str = 'codeql_local_queries') -> str:
    knowledge_kind = "QL / MetaOp" if include_metaops else "QL"
    catalog_kinds = '["ql", "metaop"]' if include_metaops else '["ql"]'
    if catalog_mode == "full":
        catalog_instructions = f"""The catalog returns the original IDs, documents and all metadata fields; it is not a QLL API index.
Read the complete enabled catalog through the full-fidelity catalog tool, in pages of 10.
Start at offset 0 and always use the returned `next_offset` until
`pagination_complete=true`; never guess or skip an offset. Do not request another page
after `next_offset` becomes null. Ten is the enforced safe maximum that prevents Pi
from truncating a page:
`chroma_get_catalog_page_full(collection_name="{catalog_collection}", include_kinds={catalog_kinds}, limit=10, offset=0)`
Use only entries actually returned by these calls. Do not infer or invent IDs."""
    elif catalog_mode == "two-stage":
        catalog_kinds = '["metaop"]'
        catalog_instructions = f"""Browse MetaOp IDs, kinds, names and descriptions (id,k,n,d) via
chroma_get_catalog_page(collection_name="{catalog_collection}", include_kinds={catalog_kinds}, limit=80, offset=0).
Follow returned next_offset when continuing.
Stop early when evidence suffices. Report any incomplete coverage. Do not infer absence from unread pages.
Fetch full catalog records for shortlisted IDs before citing them via
chroma_resolve_catalog_entries(collection_name="{catalog_collection}", catalog_ids=["<observed ID>"]) in groups of 1-5.
Use only verified IDs. Never use file tools to record catalog notes."""
        if not include_metaops:
            catalog_instructions = ''
    elif catalog_mode == "compact":
        catalog_instructions = f"""The catalog provides compact IDs, names and capability descriptions; it is not a QLL API index.
Compact keys are `id`=catalog ID, `k`=kind, `n`=name, `d`=QL description,
`c`=MetaOp category, `r`=MetaOp implementation role and `v`=validation claim.
Read the complete enabled catalog through the compact catalog tool, in pages of 80, before
matching capabilities. Start at offset 0 and always use the returned `next_offset` until
`pagination_complete=true`. Do not request another page after it becomes null:
`chroma_get_catalog_page(collection_name="{catalog_collection}", include_kinds={catalog_kinds}, limit=80, offset=0)`
Use only entries actually returned by these calls. Do not infer or invent IDs."""
    else:
        raise ValueError("catalog_mode must be 'full' or 'compact'")
    if catalog_mode == 'two-stage':
        return (metaop_policy(include_metaops) + _phase2_header(task)
                + phase2_document_retrieval(guides_collection, reference_collection,
                    cwe_collection=cwe_collection, cve_collection=cve_collection,
                    cve_id=_value(task, 'cve_id', 'rule_id', default=''))
                + f'''### Step 2: Operation Decomposition and Matching
Decompose the rule into atomic capabilities and relationships. Search existing QL queries by meaning using
chroma_query_documents(collection_name="{local_queries_collection}", query_texts=["<rule semantics>"], n_results=3).
Record exact returned QL document IDs and collection for Phase 3. Never invent catalog IDs for QL.
{catalog_instructions}
### Step 3: Coverage Check
Map each capability to retrieved evidence. Report gaps and exclusions. Verify implementations in Phase 3.
### Step 4: Rule Analysis and Planning
''' + phase2_rule_analysis(use_rag=True, task=task)
                + phase2_rag_expected_output(atomic=True, include_metaops=include_metaops).replace(
                    'Matched QL: preserve its exact catalog `id` and `n` (name)',
                    'Matched QL: preserve its exact vector result document ID and collection'))
    return (metaop_policy(include_metaops) + _phase2_header(task)
            + phase2_document_retrieval(
                guides_collection, reference_collection,
                cwe_collection=cwe_collection,
                cve_collection=cve_collection,
                cve_id=_value(task, "cve_id", "rule_id", default=""))
            + f"""### Step 2: Catalog-Guided Operation Decomposition and Matching
Decompose every requirement in the complete rule into the smallest capabilities
needed for detection, while preserving required relationships between them.
Use the {'available' if catalog_mode == 'two-stage' else 'COMPLETE'} {knowledge_kind} catalog to identify which capabilities have reusable
implementations; retain capabilities absent from the catalog as unmatched needs.
For every capability, match only actual catalog {knowledge_kind} IDs or names and
record any remaining QLL / API need. Do not invent a catalog entry merely to
cover a requirement.
Select entries from the catalog here; reading and verifying their full {knowledge_kind}
implementations belongs to Phase 3.

## {knowledge_kind} Catalog: `{catalog_collection}`
{catalog_instructions}
A response with `pagination_complete=true` means the catalog is fully read: stop
pagination immediately and continue with analysis. Do not call collection-listing tools.

{ql_metaop_matching_examples(include_metaops=include_metaops, language=_value(task, "language", default="python"))}
### Step 3: Coverage Check
Assess coverage of the original rule based on the catalog descriptions.
Treat this as provisional support; verify actual implementation behavior in Phase 3.
Do not force a match; requirements unsupported by the catalog remain uncovered.

### Step 4: Rule Analysis and Planning
"""
            + phase2_rule_analysis(use_rag=True, task=task) + phase2_rag_expected_output(atomic=True, include_metaops=include_metaops))


def phase2_with_rag_whole(
    task,
    guides_collection: str = "codeql_language_guides",
    reference_collection: str = "codeql_ql_reference",
    local_queries_collection: str = "codeql_local_queries",
    metaop_collection: str = "", include_metaops: bool = True,
    include_ql: bool = True, cwe_collection: str = "",
    cve_collection: str = "") -> str:
    if not include_ql and not include_metaops:
        return (metaop_policy(False, include_ql=False) + _phase2_header(task)
                + phase2_document_retrieval(
                    guides_collection, reference_collection, whole_rule=True,
                    cwe_collection=cwe_collection,
                    cve_collection=cve_collection,
                    cve_id=_value(task, "cve_id", "rule_id", default=""))
                + phase2_rule_analysis(use_rag=True, task=task)
                + phase2_rag_expected_output(include_metaops=include_metaops, include_ql=include_ql))
    knowledge_kind = " / ".join(name for name, enabled in (("QL", include_ql), ("MetaOp", include_metaops)) if enabled)
    ql_retrieval = f"`chroma_query_documents(collection_name=\"{local_queries_collection}\", query_texts=[\"<rule-derived natural-language query>\"], n_results=3, where={{\"type\": \"query\"}})`" if include_ql else ""
    metaop_retrieval = (f'''The configured MetaOp collection `{metaop_collection}` stores reusable capabilities.
Search it only if accessible, using rule-derived natural-language queries:
`chroma_query_documents(collection_name="{metaop_collection}", query_texts=["<rule-derived natural-language query>"], n_results=3)`
''' if include_metaops and metaop_collection else
                        "")
    return (metaop_policy(include_metaops, include_ql=include_ql) + _phase2_header(task)
            + phase2_document_retrieval(
                guides_collection, reference_collection, whole_rule=True,
                cwe_collection=cwe_collection,
                cve_collection=cve_collection,
                cve_id=_value(task, "cve_id", "rule_id", default=""))
            + f"""### Step 2: Natural-Language {knowledge_kind} Retrieval
Generate one or more natural-language queries from the original rule to search
the configured {knowledge_kind} collections. Queries may use alternative wording
or target complementary rule-level aspects, and may be refined using retrieval
results while preserving the original rule's meaning. Do not turn the rule into a
list of atomic reusable operations or match individual operations against a catalog.
No complete {knowledge_kind} catalog is provided; do not perform catalog-guided matching.
The calls below show one query; query_texts may contain multiple search strings:
{ql_retrieval}
{metaop_retrieval}

### Step 3: Coverage Check
Check whether retrieved entries jointly cover the original rule.
Similarity is not coverage.

### Step 4: Rule Analysis and Planning
"""
            + phase2_rule_analysis(use_rag=True, task=task) + phase2_rag_expected_output(include_metaops=include_metaops, include_ql=include_ql))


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
    metaop_collection: str = "", catalog_collection: str = "",
    catalog_mode: str = "compact",
    heading: str = "#### Reuse Selected QL / MetaOp Sources", include_metaops: bool = True, include_ql: bool = True) -> str:
    if not include_ql and not include_metaops:
        return ""
    knowledge_kind = " / ".join(name for name, enabled in (("QL", include_ql), ("MetaOp", include_metaops)) if enabled)
    metaop_hint = (f"MetaOp sources: use actual IDs in `{metaop_collection}` or their source files."
                   if include_metaops and metaop_collection else ("Use existing exact MetaOp source paths if available." if include_metaops else ""))
    ql_metadata = f"QL documents are marked with metadata `type=query` in the current dataset." if include_ql else ""
    catalog_resolution = (f"""QL vector results already have document IDs. Fetch them directly from their
reported collection with chroma_get_documents. Never pass QL document IDs to the catalog resolver.
Only for MetaOp catalog IDs lacking source locators, resolve up to five IDs per call with
chroma_resolve_catalog_entries(collection_name="{catalog_collection}", catalog_ids=["<MetaOp catalog ID>"]).
Use returned collection_name and document_id. Report missing IDs as unresolved.
""" if catalog_collection and catalog_mode == 'two-stage' else
        f"""Phase 2 catalog selections contain compact catalog IDs only. Resolve all selected
IDs before fetching implementations:
`chroma_resolve_catalog_entries(collection_name="{catalog_collection}", catalog_ids=["<exact_catalog_id>"])`
Use only the returned `collection_name` and `document_id`; report missing IDs as unresolved.
""" if catalog_collection and catalog_mode == "compact" else
        "Phase 2 full-fidelity catalog entries already include their exact source locators; preserve and use them directly.\n"
        if catalog_collection and catalog_mode == "full" else "")
    return f"""{heading.replace('QL / MetaOp', knowledge_kind)}
Use the {knowledge_kind} entries selected in Phase 2. Reuse any full sources
already retrieved and verified. For selected entries whose full sources have not
been inspected, fetch them using their actual `collection_name` plus `document_id`,
or their `source_path` when no Chroma document is available.
{catalog_resolution}
For Chroma-backed entries, call:
`chroma_get_documents(collection_name="<entry_collection_name>", ids=["<entry_document_id>"])`
{ql_metadata}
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
    heading: str = "#### Supplementary QL / MetaOp Retrieval (only when needed)", include_metaops: bool = True, include_ql: bool = True) -> str:
    if not include_ql and not include_metaops:
        return ""
    """Optional discovery for an unresolved detection capability, not API signatures."""
    knowledge_kind = " / ".join(name for name, enabled in (("QL", include_ql), ("MetaOp", include_metaops)) if enabled)
    ql_search = f"QL query examples:\n`chroma_query_documents(collection_name=\"{ql_collection}\", query_texts=[\"<unresolved detection pattern>\"], n_results=3, where={{\"type\": \"query\"}})`" if include_ql else ""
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
{ql_search}{metaop_search}
Use queries specific to the gap. Verify each candidate's actual semantics,
relationships and exclusions before reuse; preserve exact IDs/paths. Do not
repeat searches without a new need. Whole may search without a catalog;
Atomic relies on Phase 2 capability mappings, not an assumed full catalog.
"""


def _qll_lookup(qll_collection: str, local_queries_collection: str = "codeql_local_queries") -> str:
    collection = qll_collection or local_queries_collection
    qll_query = "<specific API or implementation need>"
    shared_collection = not qll_collection or qll_collection == local_queries_collection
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



def codeql_mcp_initial_guidance(query_path: str, include_ql: bool = True, include_metaops: bool = True) -> str:
    """CodeQL MCP guidance for the initial Phase 3 query."""
    uri = Path(query_path).resolve().as_uri()
    reuse_guidance = (
        "Read only enabled implementations selected in Phase 2; "
        "do not discover additional entries."
        if include_ql or include_metaops else ""
    )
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
listing tools. {metaop_policy(include_metaops, include_ql)}
{reuse_guidance}
Consult API documentation, QLL, guides and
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
Write a complete CodeQL query for the task language implementing the original rule, using
your own knowledge and the supplied context. No external QL/MetaOp/QLL
knowledge retrieval. Do not present guessed API usage as verified evidence.

""" + (codeql_compile_guidance() if use_codeql_compile_mcp else "") + "\n### Step 2: Save and Return\n" + phase3_expected_output(path))


def phase3_with_rag_atomic(task, phase2_output: str = "", ast_output: str = "",
                           qll_collection: str = "", local_queries_collection: str = "codeql_local_queries",
                           metaop_collection: str = "", python_stdlib_collection: str = "codeql_python_stdlib",
                           guides_collection: str = "codeql_language_guides",
                           reference_collection: str = "codeql_ql_reference",
                           catalog_collection: str = "codeql_ql_metaop_catalog",
                           catalog_mode: str = "compact",
                           include_dataflow_skeleton: bool = False, include_metaops: bool = True,
                           use_codeql_mcp: bool = False, use_codeql_compile_mcp: bool = False,
                           cwe_collection: str = "",
                           cve_collection: str = "") -> str:
    path = _ql_path(task, 1)
    return (metaop_policy(include_metaops) + _phase3_header(task, phase2_output, ast_output)
            + phase3_knowledge_sources(guides_collection, reference_collection,
                                      python_stdlib_collection, local_queries_collection,
                                      qll_collection, metaop_collection, include_metaops=include_metaops, use_codeql_mcp=use_codeql_mcp,
                                      allow_supplementary_retrieval=False,
                                       cwe_collection=cwe_collection,
                                       cve_collection=cve_collection,
                                       cve_id=_value(task, "cve_id", "rule_id", default=""))
            + "\n### Step 1: Review Available Evidence\n"
            + _exact_reuse(metaop_collection, catalog_collection, catalog_mode,
                           include_metaops=include_metaops, heading="")
            + f"""
### Step 2: API Questions for Planned Atomic Capabilities
Use the atomic capabilities in the Phase 2 plan to identify specific implementation
questions. Consult `{python_stdlib_collection}` for unresolved API usage.
Preserve the original rule and relations between covered and missing parts.
{qll_retrieval_examples(language=_value(task, "language", default="python"))}
### Step 3: Supplementary QLL Lookup (only if needed)
{_qll_lookup(qll_collection, local_queries_collection)}
### Step 4: Implement and Verify
Reuse verified patterns, implement remaining requirements, and write the query.
""" + (dataflow_query_skeleton_detailed(language=_value(task, "language", default="python"))
        if include_dataflow_skeleton else query_skeleton())
        + (codeql_mcp_initial_guidance(path, include_metaops=include_metaops) if use_codeql_mcp else "")
        + (codeql_compile_guidance() if use_codeql_compile_mcp else "")
        + "\n### Step 5: Save and Return\n"
        + phase3_expected_output(path))


def phase3_with_rag_whole(task, phase2_output: str = "", ast_output: str = "",
                          qll_collection: str = "", local_queries_collection: str = "codeql_local_queries",
                           metaop_collection: str = "", python_stdlib_collection: str = "codeql_python_stdlib",
                          guides_collection: str = "codeql_language_guides",
                          reference_collection: str = "codeql_ql_reference",
                          include_dataflow_skeleton: bool = False, include_metaops: bool = True,
                          use_codeql_mcp: bool = False, use_codeql_compile_mcp: bool = False,
                          include_ql: bool = True, cwe_collection: str = "",
                          cve_collection: str = "") -> str:
    knowledge_kind = " / ".join(name for name, enabled in (("QL", include_ql), ("MetaOp", include_metaops)) if enabled)
    path = _ql_path(task, 1)
    return (metaop_policy(include_metaops, include_ql=include_ql) + _phase3_header(task, phase2_output, ast_output)
            + phase3_knowledge_sources(guides_collection, reference_collection,
                                      python_stdlib_collection, local_queries_collection,
                                      qll_collection, metaop_collection, include_metaops=include_metaops, include_ql=include_ql, use_codeql_mcp=use_codeql_mcp,
                                      allow_supplementary_retrieval=False,
                                       cwe_collection=cwe_collection,
                                       cve_collection=cve_collection,
                                       cve_id=_value(task, "cve_id", "rule_id", default=""))
            + "\n### Step 1: Review Available Evidence\n"
            + _exact_reuse(metaop_collection, include_metaops=include_metaops, include_ql=include_ql, heading="")
            + f"""
### Step 2: Verify Required APIs
For uncertain API signatures or semantics, consult `{python_stdlib_collection}`.
### Step 3: Supplementary QLL Lookup (only if needed)
{_qll_lookup(qll_collection, local_queries_collection)}
### Step 4: Implement and Verify
{'Reuse verified ' + knowledge_kind + ' code where applicable and implement the entire rule.' if include_ql or include_metaops else 'Use verified APIs and implement the entire rule.'}
""" + (dataflow_query_skeleton_detailed(language=_value(task, "language", default="python"))
        if include_dataflow_skeleton else query_skeleton())
        + (codeql_mcp_initial_guidance(path, include_ql=include_ql, include_metaops=include_metaops) if use_codeql_mcp else "")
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
                               cwe_collection: str = "",
                               cve_collection: str = "",
                               enable_catalog_rematch: bool = False, include_metaops: bool = True, use_codeql_mcp: bool = False, use_codeql_compile_mcp: bool = False,
                               catalog_mode: str = "compact") -> str:
    knowledge_kind = "QL / MetaOp" if include_metaops else "QL"
    catalog_kinds = '["ql", "metaop"]' if include_metaops else '["ql"]'
    if catalog_mode == 'two-stage':
        catalog_kinds = '["metaop"]'
    rematch_tool = (f'chroma_get_catalog_page_full(collection_name="{catalog_collection}", include_kinds={catalog_kinds}, limit=10, offset=0)'
                    if catalog_mode == "full" else
                    f'chroma_get_catalog_page(collection_name="{catalog_collection}", include_kinds={catalog_kinds}, limit=80, offset=0)')
    rematch_page_size = 10 if catalog_mode == "full" else 80
    rematch = (f"""
#### {knowledge_kind} Catalog Rematch
Re-read the enabled catalog through Chroma in pages of {rematch_page_size}, always using the returned
`next_offset` until `pagination_complete=true`:
`{rematch_tool}`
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
                                      include_metaops=include_metaops, heading="#### Knowledge Sources (use only those required)", use_codeql_mcp=use_codeql_mcp,
                                       cwe_collection=cwe_collection,
                                       cve_collection=cve_collection,
                                       cve_id=_value(task, "cve_id", "rule_id", default=""))
            + rematch
            + _exact_reuse(metaop_collection, catalog_collection, catalog_mode,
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
                              *, collection_name: str = "", history_context: str = "",
                              cwe_collection: str = "", cve_collection: str = "",
                              include_metaops: bool = True,
                              use_codeql_mcp: bool = False, use_codeql_compile_mcp: bool = False,
                              include_ql: bool = True) -> str:
    return (metaop_policy(include_metaops, include_ql=include_ql) + _retry_header(task, previous_feedback, iteration, previous_query, phase2_output, ast_output,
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
                                      include_metaops=include_metaops, include_ql=include_ql, heading="#### Knowledge Sources (use only those required)", use_codeql_mcp=use_codeql_mcp,
                                       cwe_collection=cwe_collection,
                                       cve_collection=cve_collection,
                                       cve_id=_value(task, "cve_id", "rule_id", default=""))
            + _exact_reuse(metaop_collection,
                           include_metaops=include_metaops, include_ql=include_ql, heading="#### Reuse Phase 2 Selected QL / MetaOp Sources")
            + f"""#### API / QLL Verification
For the specific API or implementation question identified by the feedback,
consult `{python_stdlib_collection}` when API usage is uncertain; use QLL only as needed below.
{_qll_lookup(qll_collection, local_queries_collection)}
Repair the query using feedback and verified evidence.
""" + supplementary_ql_metaop_retrieval(
                local_queries_collection, metaop_collection,
                include_metaops=include_metaops, include_ql=include_ql, heading="#### Supplementary QL / MetaOp Retrieval (only when needed)")
        + """
### Step 4: Implement and Verify
Preserve correct predicates and write the complete revised plan and query.
""" + (codeql_mcp_refinement_guidance(_ql_path(task, iteration)) if use_codeql_mcp else "")
        + (codeql_compile_guidance() if use_codeql_compile_mcp else "")
        + """
### Step 5: Save and Return
Compilation and semantic tests are handled by the workflow after the file is saved.
""" + refinement_expected_output(_ql_path(task, iteration)))
