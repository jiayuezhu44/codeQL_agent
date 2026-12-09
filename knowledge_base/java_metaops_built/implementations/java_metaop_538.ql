/**
 * @name Stateful bridge taint step
 * @description Identifies bridge calls representing the raw-to-encoded additional taint step.
 * @kind problem
 * @id java_metaop_538
 */
import java

from MethodCall call
where call.getMethod().getName() = "bridge"
select call, "Stateful additional taint step: argument state raw to result state encoded."
