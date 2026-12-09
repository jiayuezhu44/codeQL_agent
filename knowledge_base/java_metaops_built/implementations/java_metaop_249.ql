/**
 * @name Get method declaration from method call
 * @description Reports the declaration of the method resolved from each method call.
 * @kind problem
 * @id java_metaop_249
 */

import java

from MethodCall call, Method target
where target = call.getMethod()
select target, "Method declaration targeted by this call."
