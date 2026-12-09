/**
 * @name Calls to methods returning float
 * @description Reports calls whose resolved target method declares a float return type.
 * @kind problem
 * @id java_metaop_212
 */
import java

from MethodCall call
where call.getMethod().getReturnType() instanceof PrimitiveType and
  call.getMethod().getReturnType().(PrimitiveType).getName() = "float"
select call, "Called method returns float."
