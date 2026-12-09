/**
 * @name Calls to methods returning records
 * @description Finds calls whose resolved target declares a record return type.
 * @kind problem
 * @id java_metaop_218
 */
import java

from MethodCall call, Method target
where target = call.getMethod() and target.getReturnType() instanceof Record
select call, "Call to a method returning a record type."
