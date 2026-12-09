/**
 * @name Get called method name
 * @description Gets the name of each method called inside method m.
 * @kind problem
 * @id java_metaop_203
 */
import java

from Method m, MethodCall call, Method targetMethod
where
  m.getName() = "m" and
  call.getEnclosingCallable() = m and
  targetMethod = call.getMethod() and
  targetMethod.getName() = "target"
select call, targetMethod.getName() as target
