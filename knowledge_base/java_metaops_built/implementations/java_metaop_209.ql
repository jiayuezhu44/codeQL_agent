/**
 * @name Calls to methods returning short
 * @description Reports method calls whose resolved target declares a short return type.
 * @kind problem
 * @id java_metaop_209
 */
import java

from MethodCall call
where call.getMethod().getReturnType().toString() = "short"
select call, "This call invokes a method that returns short."
