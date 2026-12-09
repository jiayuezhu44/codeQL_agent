/**
 * @name Method calls on Widget receivers
 * @description Checks whether a method call has a receiver of type Widget.
 * @kind problem
 * @id java/java_metaop_245
 * @severity warning
 */
import java

from MethodCall call, RefType receiverType
where
  receiverType = call.getQualifier().getType() and
  receiverType.hasName("Widget")
select call, "Method call has a receiver of type Widget."
