/**
 * @name Get the static type of a method call receiver
 * @description Reports the static type of an explicit method call receiver, excluding this.
 * @kind problem
 * @problem.severity warning
 * @id java/metaop-242
 */
import java

from MethodCall call, Expr receiver, RefType receiverType
where
  receiver = call.getQualifier() and
  not receiver instanceof ThisAccess and
  receiverType = call.getReceiverType()
select call, receiverType.toString()
