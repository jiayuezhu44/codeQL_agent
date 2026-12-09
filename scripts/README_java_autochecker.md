# Java AutoChecker experiments

One rule generates one query per iteration and experimental mode. The same query runs against every retained case database. Source files are never merged. Cases with any XML `rule-property` are excluded; labels are `expected_problems > 0`. Preparation currently retains 271 rules / 3429 buildable cases, with five cases still excluded. UnnecessaryImport case 0020 was restored using package-info.java and explicit database index-files extraction because the default Java build-mode=none excludes package-info.java. A forced rebuild of that case requires the same explicit extraction.

Run from the project root with a working Python environment containing the project's dependencies:

```powershell
python scripts/prepare_java_autochecker_dataset.py
python scripts/build_codeql_dbs.py --prepared-dir datasets/autochecker_pmd_java/prepared
python scripts/run_pilot_experiments.py --preset java --dry-run
python scripts/run_pilot_experiments.py --preset java --all --output-dir output/java_autochecker
```

Preparation refuses to overwrite existing output. The prepared dataset has already been generated in this workspace; skip preparation unless using a new `--output` directory. Building all databases is potentially lengthy. For a smoke build use `--task prepared/rule/cases/0001/task.json` with the actual full path. Database builds use Java `--build-mode=none`; missing dependencies and unsupported syntax still need review. AST extraction fails explicitly if any case database is missing or produces no nodes.

The runner defaults exclusively to `rag_atomic_no_metaop_mcp` and `rag_whole_no_metaop_mcp`. CodeQL Compile MCP is enabled for every experiment without an additional command-line option.

Before a model run, populate/verify the Java knowledge collections named in each rule's task.json:

- `guides_collection`: `codeql_java_guides`
- `python_stdlib_collection`: `codeql_java_stdlib` (legacy field name, Java content)
- `local_queries_collection`: `codeql_java_queries`
- `qll_collection`: `codeql_java_libraries`
- `catalog_collection`: `codeql_java_ql_catalog` (QL-only catalog, required by atomic mode)
- QL language reference uses the existing default `codeql_ql_reference`.

These names are configuration, not a claim that the collections exist or were populated. Change task fields to verified existing Java collection names when appropriate. No MetaOp collection is needed. Do not substitute Python content.

Each case is classified by whether any alert is emitted, independent of count or location. Per-case original SARIF evaluation is retained for diagnostics; the aggregate evaluation is the authoritative case-level metric. Failed executions are listed separately, never counted as TN or FN, and prevent overall success. Negative-only rules may succeed.

Rule XML default properties, when present, are included in the description. Defaults implemented only in PMD Java code are not automatically inferred. Such rules need description review before interpreting accuracy. Labels are supplied as task evidence, as in the existing workflow; this is iterative test-guided rule synthesis, not held-out evaluation.

Validation: `python tests/test_java_autochecker.py` exercises Java/Python prompts and multi-database execution/error aggregation without external dependencies. Full model runs additionally require functioning Codex, MCP, Chroma and Python dependencies.

Restored threshold rules: run `scripts/restore_threshold_rules.py` only on a prepared dataset missing both rules (it refuses to overwrite existing task directories). All nine original sources and labels are preserved. ExcessiveImports uses minimum=3. ExcessivePublicCount is split into fixed-configuration tasks: the base ID uses minimum=50; suffixes __minimum_2 and __minimum_1 preserve the other configurations. Task descriptions explicitly override the default threshold. The selected twenty-rule CSV is datasets/autochecker_selected_20_rules.csv and contains 22 configuration tasks. Aggregate by original_rule_id when reporting twenty-rule metrics; do not treat the configurations as independent original rules. The generic preparation script still excludes rule-property cases; apply this restoration after a fresh preparation.
