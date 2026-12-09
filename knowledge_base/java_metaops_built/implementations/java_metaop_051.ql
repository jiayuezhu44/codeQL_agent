/**
 * @name Boolean formal parameter
 * @description Reports formal parameters declared with primitive boolean type.
 * @kind problem
 * @id java/boolean-formal-parameter
 * @severity warning
 */
import java

from Parameter p
where p.getType() instanceof PrimitiveType and p.getType().(PrimitiveType).hasName("boolean")
select p, "Formal parameter has primitive boolean type."
