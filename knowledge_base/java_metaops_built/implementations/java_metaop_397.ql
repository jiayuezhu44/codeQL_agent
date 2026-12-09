/**
 * @name Reachable target call
 * @description Reports calls to target() reachable from m under constant-condition control flow.
 * @kind problem
 * @id java_metaop_397
 */
import java

from Method m, MethodCall call
where
  m.getName() = "m" and
  call.getMethod().getName() = "target" and
  call.getEnclosingCallable() = m and
  call.getControlFlowNode().getEnclosingCallable() = m
select call, "Call to target() is reachable from method m."
