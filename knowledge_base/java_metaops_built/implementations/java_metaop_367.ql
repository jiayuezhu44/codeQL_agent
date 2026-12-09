/**
 * @name Call-path node with a successor
 * @id java/metaop-367
 * @description Gets a successor of a call-path node.
 * @kind problem
 * @problem.severity recommendation
 */

import java

from MethodCall call, Callable caller, Callable successor
where
  call.getEnclosingCallable() = caller and
  call.getMethod() = successor and
  caller.getName() = "b" and
  successor.getName() = "c"
select call, "This call is a successor of a call-path node."
