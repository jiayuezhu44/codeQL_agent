/**
 * @name Define taint barrier-out
 * @description Matches the result of C.sanitize as a taint barrier.
 * @kind problem
 * @problem.severity recommendation
 * @id java/metaop/541
 */

import java
import semmle.code.java.dataflow.TaintTracking

predicate isBarrierOut(Expr node) {
  exists(MethodCall call |
    node = call and
    call.getMethod().hasName("sanitize") and
    call.getMethod().getDeclaringType().hasName("C")
  )
}

from Expr node
where isBarrierOut(node)
select node, "Taint barrier-out."
