/**
 * @name Get global-flow sinks
 * @description Gets the first argument to C.sink called from m.
 * @kind problem
 * @id java_metaop_509
 */
import java

from MethodCall call
where
  call.getMethod().getName() = "sink" and
  call.getMethod().getDeclaringType().getName() = "C" and
  call.getEnclosingCallable().getName() = "m"
select call.getArgument(0), "Global-flow sink."
