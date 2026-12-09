import java
import semmle.code.java.dataflow.DataFlow

predicate isSink(DataFlow::Node node, string state) {
  state = "raw" and exists(MethodCall c | c.getMethod().hasName("sink") and c.getMethod().getDeclaringType().hasName("C") and node.asExpr() = c.getArgument(0))
}

from DataFlow::Node node, string state
where isSink(node, state)
select node, state
