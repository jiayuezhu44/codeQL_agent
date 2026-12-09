/**
 * @name Resolve method call to target method
 * @description Identifies a call in C.a() that statically resolves to C.b().
 * @kind problem
 * @severity warning
 * @id java/metaop357
 */

import java

predicate targetCall(MethodCall call) {
  exists(Method caller, Method target |
    call.getCaller() = caller and
    caller.getName() = "a" and
    caller.getDeclaringType().getName() = "C" and
    target = call.getMethod() and
    target.getName() = "b" and
    target.getDeclaringType() = caller.getDeclaringType() and
    target.getNumberOfParameters() = 0
  )
}

from MethodCall call
where targetCall(call)
select call, "This call resolves to C.b()."

