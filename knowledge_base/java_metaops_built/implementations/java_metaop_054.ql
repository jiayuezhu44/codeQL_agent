/**
 * @name Short formal parameter
 * @description Finds formal parameters declared with primitive short type.
 * @kind problem
 * @id java_metaop_054
 */

import java

from Parameter p
where p.getType().hasName("short")
select p, "Formal parameter is declared as short."
