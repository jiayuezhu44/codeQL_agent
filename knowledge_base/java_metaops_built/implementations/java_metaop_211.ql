/**
 * @name Calls to methods returning long
 * @description Reports calls whose resolved target method returns primitive long.
 * @kind problem
 * @id java_metaop_211
 */
import java

from MethodCall call
where call.getMethod().getReturnType() instanceof PrimitiveType and
  call.getMethod().getReturnType().(PrimitiveType).hasName("long")
select call, "This call targets a method that returns long."
