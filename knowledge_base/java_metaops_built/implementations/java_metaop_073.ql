/**
 * @id java_metaop_073
 * @kind problem
 * @problem.severity warning
 */
import java

from Method m
where m.getReturnType() instanceof PrimitiveType and
  m.getReturnType().(PrimitiveType).hasName("char")
select m, "Method returns char"
