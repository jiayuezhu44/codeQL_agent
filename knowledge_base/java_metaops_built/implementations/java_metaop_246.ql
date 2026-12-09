/**
 * @name Method call on enum receiver
 * @description Identifies method calls whose explicit receiver has enum type.
 * @kind problem
 * @id java_metaop_246
 */
import java

from MethodCall call
where call.getQualifier() instanceof Expr and call.getReceiverType() instanceof EnumType
select call, "Method call is made on an enum-typed receiver."
