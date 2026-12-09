/**
 * @name Boxed formal parameter
 * @description Finds formal parameters declared with a boxed primitive type.
 * @kind problem
 * @id java/boxed-formal-parameter
 * @problem.severity warning
 */
import java

from Parameter p, BoxedType bt
where p.getType() = bt
select p, "Formal parameter has a boxed primitive type."
