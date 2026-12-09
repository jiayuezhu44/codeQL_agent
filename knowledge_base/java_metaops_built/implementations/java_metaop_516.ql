/**
 * @name Define taint sink
 * @description Reports the first argument to C.sink called from method m.
 * @kind problem
 * @id java_metaop_516
 */
import java

from Method m, MethodCall call, Expr arg
where
  m.getName() = "m" and
  call.getEnclosingCallable() = m and
  call.getMethod().getName() = "sink" and
  call.getMethod().getDeclaringType().getName() = "C" and
  arg = call.getArgument(0)
select arg, "This expression is passed to C.sink."
