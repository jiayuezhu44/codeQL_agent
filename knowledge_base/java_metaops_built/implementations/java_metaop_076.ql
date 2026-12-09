/**
 * @name Methods returning int
 * @description Identifies methods whose declared return type is the primitive int type.
 * @kind problem
 * @problem.severity warning
 * @id java/metaop-076
 */

import java

from Method method, PrimitiveType returnType
where
  returnType = method.getReturnType() and
  returnType.getName() = "int"
select method, "Method returns int."
