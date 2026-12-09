/**
 * @name String formal parameter
 * @description Reports formal parameters declared with type String.
 * @kind problem
 * @id java/metaop_050
 * @problem.severity warning
 */
import java

from Parameter p
where p.getType() instanceof TypeString
select p, "Formal parameter has type String."
