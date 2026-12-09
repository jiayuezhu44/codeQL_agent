/**
 * @name Possible virtual dispatch target
 * @description Gets possible implementation methods for virtual method calls.
 * @kind problem
 * @id java/possible-virtual-dispatch-target
 * @severity recommendation
 */
import java
import semmle.code.java.dispatch.VirtualDispatch

from VirtualMethodCall call, Callable target
where
  target = viableCallable(call) and
  target != call.getMethod() and
  target.(Method).overrides*(call.getMethod())
select target, "This method is a possible virtual dispatch target."
