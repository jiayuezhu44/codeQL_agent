/**
 * @id java_metaop_058
 * @kind problem
 * @problem.severity warning
 */
import java

from Parameter p
where p.getType().hasName("double")
select p, "Formal parameter has type double."
