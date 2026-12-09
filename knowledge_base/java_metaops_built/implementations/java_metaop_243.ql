/**
 * @name Method call on String receiver
 * @description Finds method calls whose explicit receiver has type String.
 * @kind problem
 * @id java_metaop_243
 */
import java

from MethodCall call
where call.hasQualifier() and call.getQualifier().getType().hasName("String")
select call, "Method call receiver has type String."
