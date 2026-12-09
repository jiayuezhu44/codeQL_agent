/**
 * @name Methods with array return types
 * @description Finds methods whose declared return type is an array.
 * @kind problem
 * @problem.severity warning
 * @problem.severity warning
 * @id java/metaop/082
 */
import java

from Method m
where m.getReturnType() instanceof Array
select m, "Method returns an array type."
