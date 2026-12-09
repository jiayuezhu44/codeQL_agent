/**
 * @name Float formal parameter
 * @description Identifies formal parameters declared with primitive float type.
 * @kind problem
 * @id java_metaop_057
 */
import java

from Parameter p
where
  p.getType() instanceof PrimitiveType and
  p.getType().(PrimitiveType).getName() = "float"
select p, "Formal parameter has type float."

