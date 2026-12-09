/**
 * @name Calls to methods returning double
 * @description Checks whether the resolved target of a method call declares a primitive double return type.
 * @kind problem
 * @problem.severity recommendation
 * @id java/java_metaop_213
 */
import java

from MethodCall call, Method target
where call.getMethod() = target and target.getReturnType() instanceof PrimitiveType and target.getReturnType().(PrimitiveType).hasName("double")
select call, "Call to a method returning double."
