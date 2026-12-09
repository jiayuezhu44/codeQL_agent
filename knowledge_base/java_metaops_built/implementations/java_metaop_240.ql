/**
 * @name Get the method caller
 * @description Reports calls to work() on the parameter w of the enclosing method.
 * @kind problem
 * @id java_metaop_240
 */
import java

from VirtualMethodCall call, Method m, Parameter w, VarRead receiver
where
  call.getMethod().getName() = "work" and
  call.getQualifier() = receiver and
  receiver.getVariable() = w and
  w.getCallable() = m and
  call.getEnclosingCallable() = m
select receiver, "Call to work() is made on parameter w."
