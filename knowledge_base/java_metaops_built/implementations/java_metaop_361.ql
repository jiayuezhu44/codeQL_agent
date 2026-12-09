/**
 * @name Get one direct callee of a method
 * @description Reports each resolved method called directly from a method body.
 * @kind problem
 * @problem.severity recommendation
 * @id java/metaop-361
 */

import java

from MethodCall call, Method callee
where callee = call.getMethod()
select callee, "Direct callee of a method."

