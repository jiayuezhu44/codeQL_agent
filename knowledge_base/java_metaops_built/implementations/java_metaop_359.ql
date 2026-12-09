/**
 * @name Get qualifier of a method call
 * @description Selects the explicit qualifier expression of an instance method call.
 * @kind problem
 * @id java_metaop_359
 */
import java

from MethodCall call
where call.hasQualifier() and not call.getMethod().isStatic()
select call.getQualifier(), "Method call qualifier"
