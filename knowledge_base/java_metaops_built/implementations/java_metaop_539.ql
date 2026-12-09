import java
import semmle.code.java.dataflow.DataFlow

predicate isBarrier(DataFlow::Node node, string state) {
  state = "raw" and exists(MethodCall c | c.getMethod().hasName("sanitize") and c.getMethod().getDeclaringType().hasName("C") and node.asExpr() = c)
}

from DataFlow::Node node, string state
where isBarrier(node, state)
select node, state
