/**
 * @name Methods returning float
 * @description Identifies methods declared with primitive float return type.
 * @kind problem
 * @problem.severity warning
 * @id java/metaop-078
 */
import java

from Method m
where m.getReturnType() instanceof PrimitiveType and m.getReturnType().(PrimitiveType).getName() = "float"
select m, "Method returns primitive float."
