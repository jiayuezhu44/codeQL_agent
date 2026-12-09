/**
 * @name Called method returns String
 * @description Checks whether a called method declares String as its return type.
 * @kind problem
 * @problem.severity recommendation
 * @id custom/java_metaop_205
 */

import java

from MethodCall call
where call.getMethod().getReturnType() instanceof TypeString
select call, "The called method returns String."
