/**
 * @id java/metaop-214
 * @kind problem
 * @problem.severity warning
 */

import java

from MethodCall call, Callable target, RefType boxed
where
  call.getMethod() = target and
  target.getReturnType() = boxed and
  boxed instanceof BoxedType
select call, "Call to a method returning a boxed primitive type."
