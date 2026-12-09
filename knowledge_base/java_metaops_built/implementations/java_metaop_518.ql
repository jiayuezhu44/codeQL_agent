/**
 * @name Additional taint step from bridge argument
 * @kind problem
 * @problem.severity recommendation
 * @id java/additional-bridge-taint-step
 */
import java

from MethodCall call
where
  call.getMethod().hasName("bridge") and
  call.getMethod().getDeclaringType().hasName("C") and
  call.getEnclosingCallable().hasName("m")
select call, "Argument 0 of this C.bridge call inside m has an additional taint step to its result."
