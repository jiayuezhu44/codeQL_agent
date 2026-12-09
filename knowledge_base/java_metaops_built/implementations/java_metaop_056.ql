/**
 * @name Formal parameter declared as long
 * @description Identifies formal parameters whose declared type is primitive long.
 * @kind problem
 * @id java_metaop_056
 */

import java

from Parameter p
where p.getType().hasName("long")
select p, "Formal parameter is declared as long."
