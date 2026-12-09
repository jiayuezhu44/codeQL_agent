/**
 * @name Calls to methods returning boolean
 * @description Reports calls whose resolved target method returns primitive boolean.
 * @kind problem
 * @problem.severity warning
 * @id java/metaop-206
 */
import java

from MethodCall call
where call.getMethod().getReturnType() instanceof BooleanType
select call, "The called method returns boolean."

