/**
 * @name Get entry callable in call graph
 * @description Identifies methods named main as entry callables.
 * @kind problem
 * @id java_metaop_382
 */
import java

from Method m
where m.hasName("main")
select m, "Entry callable"
