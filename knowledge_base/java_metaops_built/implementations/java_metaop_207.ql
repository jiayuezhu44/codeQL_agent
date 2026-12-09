/**
 * @name Calls to methods returning char
 * @description Reports calls whose resolved target method declares primitive char as its return type.
 * @kind problem
 * @id java_metaop_207
 * @problem.severity warning
 */

import java

from MethodCall call
where call.getMethod().getReturnType().getName() = "char"
select call, "This call targets a method that returns char."
