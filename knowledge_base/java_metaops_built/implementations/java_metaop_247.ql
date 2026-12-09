/**
 * @name Method calls on record receivers
 * @description Checks whether a method call receiver has record type.
 * @kind problem
 * @id java_metaop_247
 */
import java

from MethodCall call
where call.getReceiverType() instanceof Record
select call, "Method call receiver has record type."
