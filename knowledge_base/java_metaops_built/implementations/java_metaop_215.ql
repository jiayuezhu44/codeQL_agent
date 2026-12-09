/**
 * @id java_metaop_215
 * @kind problem
 * @problem.severity warning
 */
import java

from MethodCall call
where call.getMethod().getReturnType().getName() = "Widget"
select call, "Call to a method returning Widget."
