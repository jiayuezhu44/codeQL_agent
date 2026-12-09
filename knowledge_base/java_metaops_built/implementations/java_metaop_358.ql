/**
 * @name Calls on receivers of type A
 * @description Gets method calls whose receiver has type A.
 * @kind problem
 * @problem.severity warning
 * @id java/receiver-type-a
 */

import java

from MethodCall call
where call.getReceiverType().getName() = "A"
select call, "Receiver has type A."
