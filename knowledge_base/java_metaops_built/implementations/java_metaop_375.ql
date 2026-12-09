/**
 * @name Virtual dispatch candidate
 * @description Identifies method calls whose resolved target is an instance method and may be dynamically dispatched.
 * @kind problem
 * @problem.severity recommendation
 * @id java/virtual-dispatch-candidate
 */

import java

from MethodCall call, Method method
where
  method = call.getMethod() and
  not method.isStatic()
select call, "This call may be dispatched to an overriding instance method."
