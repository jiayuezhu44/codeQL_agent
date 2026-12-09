/**
 * @name Class type formal parameter
 * @description Finds formal parameters declared with a class type.
 * @kind problem
 * @id java_metaop_060
 */
import java

from Parameter p, Class c
where p.getType() = c and c.fromSource()
select p, "Formal parameter is declared with a class type."

