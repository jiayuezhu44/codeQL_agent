try:
    from . import java_prompt_examples as java_examples
except ImportError:
    import java_prompt_examples as java_examples

"""Shared output formats, optional data-flow skeleton, and prompt examples."""


def phase2_no_rag_expected_output() -> str:
    return """## Expected Output

### Rule Understanding
Briefly describe the detection objective.

### Implementation Plan
Describe your proposed implementation approach concisely.

End with: [PHASE_2_COMPLETE]
"""


def phase2_rag_expected_output(atomic: bool = False, include_metaops: bool = True, include_ql: bool = True) -> str:
    reusable_knowledge = (
        """### Atomic Capability Mapping
Repeat the following block for every decomposed capability:

#### Capability: [name]
- Requirement:
- Relationship to other capabilities:
- Matched QL: preserve available `catalog_id`, `collection_name`, `document_id`
  and `source_path` exactly as recorded in the catalog, or None
- Matched MetaOp: preserve available `catalog_id`, `collection_name`,
  `document_id` and `source_path` exactly as recorded in the catalog, or None
- Supported Detection Logic:
- Remaining QLL / API need:

Do not invent IDs or paths. A catalog description is provisional evidence;
full implementation verification belongs to Phase 3.
"""
        if atomic else
        """### Reusable Knowledge
- Selected QL / MetaOp entries and actual sources: names, source collections
  or catalogs, and available document IDs or source paths. Do not equate
  catalog IDs with Chroma document IDs or invent missing references.
- For each entry, identify the parts of Detection Logic it supports and
  whether the evidence is a catalog description or inspected source code.
- Uncovered detection logic or missing implementation evidence:
"""
    )
    if not include_metaops:
        reusable_knowledge = reusable_knowledge.replace(
            "- Matched MetaOp: preserve available `catalog_id`, `collection_name`,\n"
            "  `document_id` and `source_path` exactly as recorded in the catalog, or None\n", "")
        reusable_knowledge = reusable_knowledge.replace("QL / MetaOp", "QL")
    if not include_ql:
        reusable_knowledge = reusable_knowledge.replace(
            "- Matched QL: preserve available `catalog_id`, `collection_name`, `document_id`\n"
            "  and `source_path` exactly as recorded in the catalog, or None\n", "")
        reusable_knowledge = reusable_knowledge.replace("QL / MetaOp", "MetaOp")
        if not include_metaops:
            reusable_knowledge = """### QLL / API Knowledge
- Confirmed QLL / API knowledge and actual sources, if already available:
- Documentation evidence supporting the detection logic:
- Unresolved QLL / API questions to verify in Phase 3:
Do not invent API verification or sources; write None when unavailable.
"""
    return f"""## Expected Output

### Rule Understanding
- Detection objective:
- Required analysis techniques (one or more):
  AST / Control-flow / Data-flow / Taint.
- Brief rationale for the selected techniques:

### Detection Logic
Describe the complete decision logic coherently: how conditions combine,
how entities relate, what is excluded, and which code element should carry
the alert. Specify the element by rule semantics, not sample line numbers.

### Data-flow Model
If applicable, specify Source, Sink, Sanitizer / Barrier and additional
flow steps. Otherwise write Not applicable.

### Query Structure
- Query structure: [write exactly one value: problem or path-problem]
Choose `path-problem` only when the query must report a source-to-sink path;
otherwise choose `problem`, including data-flow queries without path reporting.
Replace the bracketed instruction with exactly one value. Do not output both alternatives.

{reusable_knowledge}
Record only evidence actually available. Leave unverified QLL / API questions
for Phase 3; do not claim that an API has been verified without supporting evidence.

End with: [PHASE_2_COMPLETE]
"""


def analysis_technique_examples(language: str = "python") -> str:
    if language == "java":
        return java_examples.analysis_examples()

    return """### Analysis Guidance

Choose techniques based on rule semantics.
Multiple techniques may be combined.

1. AST (Structural Matching)
   Use for syntax and structural patterns.
   Identify calls, arguments, literals, node relationships,
   required conditions, and exclusions.
   Example: Detect `requests.get(..., verify=False)`,
   where `verify=False` belongs to the same call.

2. Control-flow (Execution Paths)
   Use for execution order, guards, branches, or reachability.
   Identify sensitive operations, security checks, and
   required path conditions.
   Example: Detect a sensitive operation reachable
   without an effective authorization check.

3. Data-flow / Taint (Value Propagation)
   Use when detection depends on value or taint propagation.
   Identify:
   - Source: where relevant data originates.
   - Sink: where the data is used.
   - Sanitizer/Barrier: what blocks unsafe propagation.
   - Additional Taint Steps: propagation not already modeled.
   Determine whether local/global flow or taint is needed.
   Example: User-controlled input reaches `eval()`
   through assignments or transformations.

Use only the required techniques and components.
Do not force data-flow modeling onto AST-only rules.
"""


def ql_metaop_matching_examples(include_metaops: bool = True, language: str = "python") -> str:
    if language == "java":
        return java_examples.matching_examples(include_metaops)

    """Illustrate catalog matching granularity without inventing local IDs."""
    knowledge_kind = "QL / MetaOp" if include_metaops else "QL"
    return f"""### Catalog Matching Examples

Example 1 - AST:
Rule: Detect `requests.get()` calls with `verify=False`.
Required capabilities:
- Match the target function call.
- Match the named argument and its Boolean value.
- Preserve the relation that the argument belongs to that same call.

Example 2 - Control-flow:
Rule: Detect a sensitive operation reachable without an effective authorization check.
Required capabilities:
- Identify the sensitive operation.
- Identify the relevant authorization check.
- Represent the required execution-path or reachability relationship.

Example 3 - Data-flow / Taint:
Rule: Detect user-controlled input reaching a filesystem path operation.
Real CodeQL reference: the Python data-flow guide contains a
`RemoteToFileConfiguration` example with `RemoteFlowSource` and
`FileSystemAccess.getAPathArgument()`.
Source: https://github.com/github/codeql/blob/main/docs/codeql/codeql-language-guides/analyzing-data-flow-in-python.rst
Required capabilities:
- Identify the source and sink.
- Represent the propagation relationship.
- Add barriers or extra flow steps only when required.

Catalog matching procedure:
1. Match these required capabilities against actual {knowledge_kind} entries
   in the PROVIDED catalog; examples do not imply that a matching entry exists.
2. Preserve relationships between matched capabilities.
3. Record exact catalog IDs/paths for real matches.
4. Mark unsupported capabilities or compositions as uncovered; never invent IDs.

The public CodeQL example is a detection-pattern reference, not evidence that
these entries exist in the local catalog.
"""


def qll_retrieval_examples(heading: str = "### API Retrieval Few-shot Examples", language: str = "python") -> str:
    if language == "java":
        return java_examples.api_examples(heading)

    """API-first retrieval examples with supplementary QLL verification."""
    return f"""{heading}
Use rule-specific terms against the configured CodeQL Python API docs.

Example 1 - AST: find an explicitly named argument in a Python call.
Need: inspect the value of a named argument of the same call expression.
Queries:
- "Python CodeQL Call named argument expression AST"
- "Python CodeQL Call getANamedArg named argument"
Verified candidate: Python `Call` documents `getANamedArg()`; check its
signature and applicable constraints in the actual QLL version before use.
Source: https://codeql.github.com/codeql-standard-libraries/python/semmle/python/Exprs.qll/type.Exprs%24Call.html

Example 2 - Control-flow: determine whether a sensitive operation can execute
without a required guard.
Need: represent the relevant control-flow nodes and the reachability or path
condition between the guard and sensitive operation.
Queries:
- "Python CodeQL control-flow graph nodes and successor relationships"
- "Python CodeQL reachability guarded operation control-flow analysis"
Do not assume a particular predicate exists; inspect the retrieved guide and
verify the corresponding class and API in the configured library version.

Example 3 - Data-flow: model an input reaching a sensitive use.
Need: identify source, sink and a taint propagation relationship.
Queries:
- "Python CodeQL DataFlow ConfigSig isSource isSink"
- "Python CodeQL TaintTracking Global flow and optional barrier"
Verified concepts: `DataFlow::ConfigSig`, `isSource`, `isSink`,
`isBarrier`, and `TaintTracking::Global` are documented by CodeQL.
Source: https://github.com/github/codeql/blob/main/docs/codeql/codeql-language-guides/analyzing-data-flow-in-python.rst

These are retrieval examples, not assumptions about the task; verify the
versioned APIs and use only the techniques required by the rule.
"""


def query_skeleton() -> str:
    """Let the model choose one query structure from the Phase 2 plan."""
    return """### Choose One QL Query Structure

Choose the query structure from the Phase 2 analysis:

- For AST, syntax, control-flow or other structural matching, write an
  ordinary `@kind problem` query.
- For data-flow or taint analysis without path reporting, use
  `DataFlow::Global` or `TaintTracking::Global` with `@kind problem`.
- Only when the result must report a source-to-sink path, use
  `@kind path-problem` and the generated module's `PathGraph`.

Use one structure appropriate to the rule. Do not combine multiple query
skeletons, and do not force data-flow analysis onto an AST-only rule.

### General QL Query Structure
```ql
/**
 * @name [rule name]
 * @description [detection goal]
 * @kind [problem or path-problem, according to rule semantics]
 * @id [rule id]
 */
// Import verified libraries for the chosen language.
// Define the required predicates and relationships for the rule.
// Select the correct alert element; for path queries use the verified path format.
```
Use `@kind problem` for ordinary alerts and `@kind path-problem` only
when reporting flow paths. Never copy placeholders as executable QL.
"""


def iteration_plan_output_format() -> str:
    """Reuse the supplied Phase 2 plan's structure for every implementation round."""
    return """Revise the latest supplied analysis plan using the available evidence.
For the first implementation round, use the initial Phase 2 plan as the baseline.
Preserve the Phase 2 plan's section headings and structure, including its
mode-specific knowledge mappings when present. Update their contents to reflect
the plan actually used for this query; distinguish hypotheses from verified facts.
Return the complete updated plan, even if unchanged. Do not return only a change
summary or refer to earlier sections instead of reproducing them.
Do not claim this iteration passed the outer workflow's tests before they run.
Wrap only the plan in these markers, replacing the placeholder with its full text:
[ITERATION_PLAN]
<Complete plan in the same format as the supplied Phase 2 plan>
[/ITERATION_PLAN]
Do not include the Phase 2 completion marker in this iteration's response.
"""


def phase3_expected_output(file_path: str) -> str:
    return f"""## Expected Output
Write the complete `.ql` file to `{file_path}` using an available file-writing tool.
Do not run the outer workflow's compilation, query execution, SARIF generation
or evaluation yourself. When CodeQL LSP instructions are present, complete the
requested LSP diagnostics and formatting before returning.
{iteration_plan_output_format()}
End with exactly:
QUERY_FILE_PATH: {file_path}
"""


def refinement_expected_output(file_path: str) -> str:
    return f"""## Expected Output
Write the revised complete `.ql` file to `{file_path}` using an available file-writing tool.
{iteration_plan_output_format()}
End with exactly:
QUERY_FILE_PATH: {file_path}
"""


def dataflow_query_skeleton_detailed(language: str = "python") -> str:
    if language == "java":
        return java_examples.dataflow_template()

    """Python path-query TEMPLATE, based on official CodeQL guidance.

    Non-executable placeholders must be replaced with verified predicates.
    Only inject this when the query must report a source-to-sink path.
    """
    return """### Detailed Python Taint Path-Query Skeleton
Use this TEMPLATE only when the rule requires reporting a source-to-sink path.
It is not a ready-to-compile QL query. Replace the source, sink, barrier and
any extra-flow placeholders using verified QLL evidence. For data-flow or
taint analysis without path reporting, use `@kind problem` instead.

```ql
/**
 * @name [Rule name]
 * @description [What unsafe flow the rule detects]
 * @kind path-problem
 * @problem.severity warning
 * @id [unique-rule-id]
 */
import python
import semmle.python.dataflow.new.DataFlow
import semmle.python.dataflow.new.TaintTracking

module MyConfiguration implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node source) {
    /* TODO: verified source predicate, for example a RemoteFlowSource */
  }

  predicate isSink(DataFlow::Node sink) {
    /* TODO: verified sink predicate at the dangerous argument */
  }

  // Optional: include only when required by rule semantics.
  predicate isBarrier(DataFlow::Node node) {
    /* TODO: verified barrier predicate; otherwise remove this predicate */
  }

  // Optional: only for propagation absent from standard library modeling.
  predicate isAdditionalFlowStep(DataFlow::Node from, DataFlow::Node to) {
    /* TODO: verified additional flow step; otherwise remove */
  }
}

// Choose exactly one flow semantics according to the Phase 2 analysis.
// Uncomment one declaration and delete the other before saving the query:
// module MyFlow = DataFlow::Global<MyConfiguration>;
// module MyFlow = TaintTracking::Global<MyConfiguration>;
import MyFlow::PathGraph

from MyFlow::PathNode source, MyFlow::PathNode sink
where MyFlow::flowPath(source, sink)
select sink.getNode(), source, sink,
  "Potential unsafe flow from $@.", source.getNode(), "source"
```

Official structure: https://github.com/github/codeql/blob/main/docs/codeql/codeql-language-guides/analyzing-data-flow-in-python.rst
Do not copy empty predicates into a final query. Replace placeholders with
implementations justified by evidence available in the current mode.
This template is for Python, not Java.
"""


def codeql_compile_guidance() -> str:
    return """
#### Compile the Candidate Query
Call the codeql_compile MCP tool with the complete QL text as query_text;
no candidate file needs to be saved first. Each iteration permits at most
5 compilation calls, including failures and timeouts; each compile has a
90-second timeout. Revise using the returned errors and remaining call count.
After success, save exactly the validated text to the required final query file.
If all calls fail, save the latest candidate and explicitly report that it
has not passed compilation. Do not claim compilation proves semantic correctness.
Only this compile MCP is authorized for in-iteration compilation; do not run
CodeQL through the shell or perform the outer workflow's execution/evaluation.
"""
