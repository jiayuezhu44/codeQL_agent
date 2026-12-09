/**
 * @name Short parameter declarations
 * @description Identifies method and constructor parameters declared as primitive short.
 * @kind problem
 * @id java_metaop_230
 */
import java

from Parameter p
where p.getType().hasName("short")
select p, "Parameter is declared as short."
