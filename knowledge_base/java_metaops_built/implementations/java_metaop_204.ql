/**
 * @name Get return type of called method
 * @description Finds method calls whose resolved return type is java.lang.String.
 * @kind problem
 * @id java_metaop_204
 */
import java

from MethodCall call
where call.getMethod().getReturnType() instanceof Class
  and call.getMethod().getReturnType().(Class).hasQualifiedName("java.lang", "String")
select call, "Called method returns java.lang.String."
