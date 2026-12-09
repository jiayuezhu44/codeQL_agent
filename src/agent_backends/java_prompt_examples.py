"""Adapted official Java CodeQL examples; reviewed 2026-11-16.

Illustrations are not evidence of entries in the local retrieval catalog.
"""

BASIC = 'https://codeql.github.com/docs/codeql-language-guides/basic-query-for-java-code/'
LIBRARY = 'https://codeql.github.com/docs/codeql-language-guides/codeql-library-for-java/'
FLOW = 'https://codeql.github.com/docs/codeql-language-guides/analyzing-data-flow-in-java/'
CALL = 'https://codeql.github.com/codeql-standard-libraries/java/semmle/code/java/Expr.qll/type.Expr$MethodCall.html'

def analysis_examples():
    return """### Java Analysis Guidance

Choose analysis techniques according to the rule semantics.
Multiple techniques may be combined when the rule requires them.

1. AST / Structural Matching
   Use when detection depends only on Java syntax, declarations,
   expressions, calls, arguments, literals, modifiers, annotations,
   types, or structural relationships.

   Identify:
   - Relevant declarations or expressions.
   - Method / constructor calls and their resolved targets when required.
   - Arguments, qualifiers, literals, fields, variables, or annotations.
   - Structural relationships between those elements.
   - Required inclusions and exclusions.

   Example:
   Detect calls to `Runtime.exec(...)` whose command argument is a
   string literal.

   Required reasoning:
   - Match the method call.
   - Resolve the invoked method when the rule depends on its identity.
   - Select the relevant argument from that same call.
   - Check whether that argument has the required AST form.

   Do not introduce control-flow or data-flow analysis when structural
   matching alone fully captures the rule.

2. Call Resolution / Call Graph
   Use when the rule depends on which method or constructor is invoked,
   caller-callee relationships, overriding, inheritance, or dynamic
   dispatch.

   Identify:
   - The call expression.
   - Its resolved target where available.
   - Relevant declaring type and method signature.
   - Caller / callee relationships.
   - Override or dispatch relationships when required.

   Example:
   Detect calls that ultimately invoke a security-sensitive API through
   an overridden or dynamically dispatched method.

   Do not treat a textual method name match as equivalent to resolving
   the actual target method.

3. Control-flow (Execution Paths)
   Use when detection depends on execution order, branching, reachability,
   guards, loops, early exits, exception paths, dominance, or
   post-dominance.

   Identify:
   - The relevant operation or statement.
   - The relevant check, guard, branch, or exit.
   - Their corresponding control-flow nodes or basic blocks when needed.
   - The precise relation required by the rule:
     predecessor / successor, reachability, dominance, post-dominance,
     or branch-specific execution.

   Example:
   Detect a sensitive operation that can execute without being
   effectively guarded by an authorization check.

   Important:
   - Finding an `IfStmt` in the AST does not prove that it guards another
     operation.
   - Lexical nesting does not by itself prove reachability or dominance.
   - Use only the control-flow relation actually required by the rule.

4. Local Data-flow
   Use when detection depends on value propagation within a single
   method or callable.

   Identify:
   - Source node.
   - Destination / sink node.
   - Whether value-preserving local flow is sufficient.
   - Any relevant expression-to-node or parameter-to-node conversion.

   Example:
   A method parameter is assigned through local variables and later used
   as an argument to a sensitive API in the same method.

   Prefer local flow when the complete propagation stays within one
   callable, because it is generally cheaper and more precise than
   global flow.

5. Global Data-flow
   Use when value propagation crosses method, constructor, field, or
   other interprocedural boundaries.

   Identify:
   - Source.
   - Sink.
   - Required interprocedural propagation.
   - Optional barriers.
   - Optional additional flow steps only when standard library modeling
     does not capture required semantics.

   Example:
   A value returned by `System.getenv(...)` flows through helper methods
   before reaching the argument of `new java.net.URL(...)`.

   Use `DataFlow::Global<ConfigSig>` when the relevant propagation is
   value-preserving.

6. Taint Tracking
   Use when unsafe influence should propagate through transformations
   that are not strictly value-preserving.

   Identify:
   - Source: where untrusted or relevant data originates.
   - Sink: where unsafe influence matters.
   - Sanitizer / Barrier: what blocks propagation.
   - Additional Taint Steps: only when required propagation is not already
     modeled by the standard library.
   - Whether local or global taint tracking is required.

   Example:
   User-controlled input is concatenated with other strings and later
   reaches a command-execution API.

   Use taint tracking rather than ordinary data flow when transformations
   such as string concatenation should preserve unsafe influence even
   though the exact value changes.

7. SSA / Def-Use
   Use when the rule depends on specific definitions, redefinitions,
   uses, reaching definitions, or merged values rather than generic
   data propagation.

   Identify:
   - The relevant variable or value.
   - Its definition.
   - The corresponding use.
   - Redefinitions that kill an earlier definition.
   - Merge / phi-like behavior when control-flow joins are relevant.

   Example:
   Determine whether a particular assignment is the definition that
   reaches a later variable use after conditional branches.

   Do not substitute ordinary AST variable matching for SSA semantics
   when the identity of the reaching definition matters.

8. Exception-flow
   Use when rule semantics depend on thrown exceptions, catch handlers,
   finally blocks, exceptional exits, or propagation to callers.

   Identify:
   - Throwing operation.
   - Exception type.
   - Matching catch / handler when relevant.
   - Whether the exception escapes the current callable.
   - Exceptional control-flow relation if required.

   Example:
   Detect a sensitive operation whose failure exception can escape
   without being handled by the current method.

9. Concurrency
   Use only when the rule depends on synchronization, threads, locks,
   volatile fields, shared state, or concurrency-specific semantics.

   Identify:
   - Shared state or relevant field.
   - Synchronization construct or lock.
   - Thread-related operation.
   - The specific concurrency relation required by the rule.

General selection rules:
- Start from the rule semantics, not from whichever API is easiest to find.
- Use the smallest combination of techniques that fully expresses the rule.
- Do not force data-flow modeling onto AST-only rules.
- Do not infer control-flow from lexical nesting.
- Do not infer data-flow merely because two AST expressions reference the
  same variable.
- Do not infer call-graph semantics from method-name matching alone.
- Distinguish value-preserving data flow from taint propagation.
- Prefer local analysis when it is sufficient; use global analysis only
  when the rule requires interprocedural reasoning.
- Add barriers, sanitizers, or additional flow steps only when justified
  by the rule semantics and verified against the configured QLL version.
- If the rule requires several techniques, preserve the relationships
  between them rather than treating their results as independent matches.
"""

def matching_examples(include_metaops=True):
    kind = "QL / MetaOp" if include_metaops else "QL"

    return f"""### Java Catalog Matching Examples

Example 1 - AST:
Rule: Detect calls to `Runtime.exec(...)` whose command argument is a
string literal.

Required capabilities:
- Match a method call.
- Resolve the called method to `java.lang.Runtime.exec`.
- Access the relevant argument of that same call.
- Determine whether that argument is a string literal.
- Preserve the relation between the call, resolved method, and argument.

Example 2 - Control-flow:
Rule: Detect a sensitive operation that can execute on a path where the
required authorization check has not effectively guarded that operation.

Required capabilities:
- Identify the sensitive operation.
- Identify the relevant authorization check.
- Map the relevant program elements to control-flow nodes or basic blocks.
- Represent reachability between the check and the sensitive operation.
- Represent branch-sensitive control-flow when the authorization condition
  determines whether the sensitive operation is reachable.
- Use dominance / post-dominance when required by the rule semantics.

Real CodeQL references:
- Java control-flow libraries provide control-flow nodes, basic blocks,
  predecessor/successor relations, reachability, and dominance predicates.
- `semmle.code.java.controlflow.Dominance` provides `dominates`,
  `strictlyDominates`, `postDominates`, and related predicates.

Sources:
https://codeql.github.com/codeql-standard-libraries/java/
https://codeql.github.com/codeql-standard-libraries/java/semmle/code/java/controlflow/Dominance.qll/module.Dominance.html

Example 3 - Data-flow / Taint:
Rule: Detect a value obtained from `System.getenv(...)` that flows into
the URL argument of `new java.net.URL(...)`.

Real CodeQL reference:
The official Java/Kotlin data-flow guide contains a complete example that
defines a `GetenvSource`, uses a `DataFlow::ConfigSig`, treats the argument
to the `java.net.URL` constructor as a sink, and applies global data flow
between the two.

Source:
https://github.com/github/codeql/blob/main/docs/codeql/codeql-language-guides/analyzing-data-flow-in-java.rst

Required capabilities:
- Match the `System.getenv(...)` source call.
- Represent the source expression as a data-flow node.
- Match construction of `java.net.URL`.
- Identify the relevant constructor argument as the sink.
- Represent interprocedural propagation from source to sink.
- Distinguish local flow from global flow.
- Add barriers or additional flow steps only when required by the rule.
- Use taint tracking instead of value-preserving data flow when the
  propagation semantics require non-value-preserving steps.

Catalog matching procedure:
1. Decompose the rule into atomic required capabilities before retrieval.
2. Match each required capability against actual {kind} entries in the
   PROVIDED catalog; examples do not imply that a matching entry exists.
3. Preserve structural and semantic relationships between matched
   capabilities, such as:
   - argument -> same method call,
   - call -> resolved target method,
   - source -> propagation -> sink,
   - authorization check -> control-flow path -> sensitive operation.
4. Prefer the smallest set of catalog entries that jointly covers the
   required semantics.
5. Record exact catalog IDs / paths for every real match.
6. If one catalog entry covers only part of a required capability, mark
   the remaining part as uncovered instead of treating the whole
   capability as covered.
7. Mark unsupported capabilities or unsupported compositions as
   uncovered; never invent catalog IDs, QL predicates, or API mappings.
8. Do not infer DataFlow / ControlFlow coverage from AST-only MetaOps.
   For example, locating an `if` statement does not establish dominance,
   reachability, or path-sensitive authorization semantics.
9. Treat public CodeQL examples only as detection-pattern references.
   They are not evidence that equivalent entries exist in the local
   catalog.
"""

def api_examples(heading):
    return f"""{heading}
Use rule-specific terms against the configured CodeQL Java/Kotlin API docs.

Example 1 - AST: inspect a specific argument of a Java method call.
Need: resolve the target method and inspect the relevant argument belonging
to that same call expression.
Queries:
- "Java CodeQL MethodCall getArgument method call argument AST"
- "Java CodeQL MethodCall getMethod resolved target method"
- "Java CodeQL Call getArgument expression"
Verified candidates:
- Java `MethodCall` documents `getMethod()`.
- Java `Call` / `MethodCall` document `getArgument()` and `getAnArgument()`.
Check the exact receiver type, signature, indexing semantics, and applicable
constraints in the configured QLL version before use.
Source:
https://codeql.github.com/codeql-standard-libraries/java/

Example 2 - Control-flow: determine whether a sensitive operation can execute
without being effectively guarded by a required check.
Need: represent the relevant control-flow nodes or basic blocks and verify
the required reachability, dominance, or post-dominance relationship.
Queries:
- "Java CodeQL control flow BasicBlock predecessor successor"
- "Java CodeQL Dominance dominates strictlyDominates postDominates"
- "Java CodeQL guarded operation reachability control flow"
Verified concepts:
- The Java control-flow library exposes CFG and basic-block abstractions.
- `semmle.code.java.controlflow.Dominance` documents `dominates`,
  `strictlyDominates`, `postDominates`, `strictlyPostDominates`,
  `iDominates`, and `dominanceFrontier`.
Do not infer control-flow coverage from merely finding an `if` statement;
inspect the retrieved API and choose only the relation required by the rule.
Source:
https://codeql.github.com/codeql-standard-libraries/java/semmle/code/java/controlflow/Dominance.qll/module.Dominance.html

Example 3 - Data-flow / Taint: model an input reaching a sensitive use.
Need: identify source and sink nodes and represent the required propagation
relationship, using value-preserving flow or taint tracking as appropriate.
Queries:
- "Java CodeQL DataFlow ConfigSig isSource isSink"
- "Java CodeQL DataFlow Global flow localFlow exprNode parameterNode"
- "Java CodeQL TaintTracking Global localTaint barrier additional flow step"
Verified concepts:
- `DataFlow::Node`, `DataFlow::exprNode(...)`,
  `DataFlow::parameterNode(...)`, and `DataFlow::localFlow(...)`.
- `DataFlow::ConfigSig` with `isSource`, `isSink`, optional `isBarrier`,
  and optional `isAdditionalFlowStep`.
- `DataFlow::Global<ConfigSig>` for global value-preserving flow.
- `TaintTracking::Global<ConfigSig>` for global taint propagation.
- `RemoteFlowSource` is available as a predefined remote-input abstraction.
Source:
https://github.com/github/codeql/blob/main/docs/codeql/codeql-language-guides/analyzing-data-flow-in-java.rst

Retrieval procedure:
1. Start from the rule's atomic semantic need, not from a guessed API name.
2. Search the configured Java/Kotlin API documentation with language,
   program element, relation, and analysis-layer terms.
3. Prefer direct documented APIs when they fully represent the required
   capability.
4. If an API name is found, verify:
   - declaring class or module,
   - parameter and return types,
   - receiver constraints,
   - import path,
   - behavior in the configured CodeQL library version.
5. For control-flow and data-flow requirements, do not substitute AST APIs
   merely because they mention the same source construct.
6. Use supplementary QLL source inspection only when documentation is
   insufficient to resolve semantics, inheritance, visibility, or exact
   predicate behavior.
7. Distinguish:
   - AST structure,
   - call resolution,
   - control-flow reachability / dominance,
   - local data flow,
   - global data flow,
   - taint propagation.
   Do not treat them as interchangeable.
8. Retrieve barriers, sanitizers, or additional flow steps only when the
   rule semantics actually require them.
9. Record the exact verified API / QLL path used by the final query.
10. If no verified API or composition supports the required capability,
    mark it unsupported instead of inventing a predicate.

These are retrieval examples, not assumptions about the task. Verify the
versioned Java/Kotlin APIs and use only the techniques required by the rule.
"""

def dataflow_template():
    return f'''### Detailed Java Taint Path-Query Skeleton
Use this TEMPLATE only when the rule requires reporting a source-to-sink path.
It is not a ready-to-compile QL query. Replace the source, sink, barrier and
extra-flow placeholders using verified Java QLL evidence. For data-flow or
taint analysis without path reporting, use `@kind problem` instead.

~~~ql
/**
 * @name [Rule name]
 * @description [What unsafe flow the rule detects]
 * @kind path-problem
 * @problem.severity warning
 * @id [unique-rule-id]
 */
import java
import semmle.code.java.dataflow.DataFlow
import semmle.code.java.dataflow.TaintTracking

module MyConfiguration implements DataFlow::ConfigSig {{
  predicate isSource(DataFlow::Node source) {{
    /* TODO: verified source predicate */
  }}

  predicate isSink(DataFlow::Node sink) {{
    /* TODO: verified sink predicate */
  }}

  // Optional: include only when required by rule semantics.
  predicate isBarrier(DataFlow::Node node) {{
    /* TODO: verified barrier predicate; otherwise remove */
  }}

  // Optional: only for propagation absent from standard library modeling.
  predicate isAdditionalFlowStep(DataFlow::Node from, DataFlow::Node to) {{
    /* TODO: verified additional flow step; otherwise remove */
  }}
}}

// Choose exactly one flow semantics according to the rule:
// module MyFlow = DataFlow::Global<MyConfiguration>;
// module MyFlow = TaintTracking::Global<MyConfiguration>;

import MyFlow::PathGraph

from MyFlow::PathNode source, MyFlow::PathNode sink
where MyFlow::flowPath(source, sink)
select sink.getNode(), source, sink,
  "Potential unsafe flow from $@.", source.getNode(), "source"
~~~

Official structure: {FLOW}

Use `DataFlow::Global` for value-preserving global flow and
`TaintTracking::Global` when taint should survive non-value-preserving
transformations. Add barriers or additional flow steps only when required.
Do not copy empty predicates into a final query. Replace all placeholders
with implementations justified by verified Java QLL evidence.
'''
