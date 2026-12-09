/**
 * @name Get one taint path
 * @description Reports a taint path from args[0] to an argument passed to sink.
 * @kind path-problem
 * @problem.severity warning
 * @id java_metaop_520
 */
import java
import semmle.code.java.dataflow.DataFlow
import semmle.code.java.dataflow.TaintTracking

module Config implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node source) {
    exists(ArrayAccess access |
      access.getIndex() = 0 and
      source = DataFlow::exprNode(access)
    )
  }

  predicate isSink(DataFlow::Node sink) {
    exists(MethodCall call |
      call.getMethod().hasName("sink") and
      sink = DataFlow::exprNode(call.getArgument(0))
    )
  }
}

module Flow = TaintTracking::Global<Config>;
import Flow::PathGraph

from Flow::PathNode source, Flow::PathNode sink
where Flow::flowPath(source, sink)
select sink.getNode(), source, sink, "Taint flows from $@.", source.getNode(), "source"

