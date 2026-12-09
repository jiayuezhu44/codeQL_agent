/**
 * @name Get called method signature
 * @description Reports the signature of calls to the method named target.
 * @kind problem
 * @problem.severity warning
 * @id java/metaop-248
 */

import java

from MethodCall call
where call.getMethod().getName() = "target"
select call, call.getMethod().getSignature()
