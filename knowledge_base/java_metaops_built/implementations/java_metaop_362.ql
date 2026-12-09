/**
 * @name Get one direct caller of a method
 * @description Reports a method that directly calls another method.
 * @kind problem
 * @id java_metaop_362
 */
import java

from MethodCall call, Callable caller, Callable callee
where
  call.getEnclosingCallable() = caller and
  call.getMethod() = callee
select caller, "Directly calls $@.", callee, callee.getName()
