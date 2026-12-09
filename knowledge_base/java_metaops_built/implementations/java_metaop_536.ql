import java
import semmle.code.java.dataflow.DataFlow

predicate isSource(DataFlow::Node node, string state) {
  state = "raw" and exists(Parameter p | p = node.asParameter() and p.getName() = "input" and p.getCallable().getName() = "m" and p.getCallable().getDeclaringType().hasName("C"))
}

from DataFlow::Node node, string state
where isSource(node, state)
select node, state
