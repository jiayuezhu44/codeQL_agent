/**
 * @name Calls to methods returning int
 * @description Finds calls whose resolved target method declares primitive int as its return type.
 * @kind problem
 * @id java_metaop_210
 */
import java

from MethodCall call, Method target
where target = call.getMethod() and
  target.getReturnType().hasName("int")
select call, "Called method returns int."

