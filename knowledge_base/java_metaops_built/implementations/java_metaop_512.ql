/**
 * @name Define barrier-out
 * @description Matches only the result of C.sanitize calls.
 * @kind problem
 * @id java_metaop_512
 */
import java

predicate isBarrierOut(Expr node) {
  exists(MethodCall sanitize |
    node = sanitize and
    sanitize.getMethod().getName() = "sanitize"
  )
}

from Expr node
where isBarrierOut(node)
select node, "This C.sanitize call result is a barrier-out."
