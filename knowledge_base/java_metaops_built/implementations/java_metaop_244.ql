/**
 * @name Calls on boxed primitive receivers
 * @description Finds method calls whose receiver has a boxed primitive type.
 * @kind problem
 * @problem.severity warning
 * @id java/metaop-244
 */
import java

from MethodCall call, Expr receiver, BoxedType boxed
where
  receiver = call.getQualifier() and
  boxed = receiver.getType()
select call, "Method call on boxed primitive receiver"
