/**
 * @name Calls to methods returning byte
 * @description Reports calls whose resolved target declares a byte return type.
 * @kind problem
 * @id java_metaop_208
 */

import java

from MethodCall call
where
  call.getMethod().getReturnType() instanceof PrimitiveType and
  call.getMethod().getReturnType().getName() = "byte"
select call, "This call invokes a method returning byte."

