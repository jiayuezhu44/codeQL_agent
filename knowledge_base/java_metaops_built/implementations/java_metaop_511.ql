/**
 * @id java_metaop_511
 * @kind problem
 * @problem.severity warning
 */
import java
import semmle.code.java.dataflow.DataFlow

predicate isBarrierIn(DataFlow::Node node) {
  exists(MethodCall call |
    call.getMethod().hasQualifiedName("", "C", "sanitize") and
    node = DataFlow::exprNode(call)
  )
}

from DataFlow::Node node
where isBarrierIn(node)
select node, "Barrier-in: result of C.sanitize"

