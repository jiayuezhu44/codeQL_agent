/**
 * @name Tainted data reaches sink
 * @description Extract source and sink locations from a taint path.
 * @kind path-problem
 * @problem.severity warning
 * @id java/tainted-data-reaches-sink
 */
import java
import semmle.code.java.dataflow.TaintTracking

module Config implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node source) {
    exists(ArrayAccess access, Parameter parameter |
      parameter.getName() = "args" and
      access.getArray() = parameter.getAnAccess() and
      access.getIndex() = 0 and
      source.asExpr() = access
    )
  }

  predicate isSink(DataFlow::Node sink) {
    exists(MethodCall call |
      call.getMethod().getName() = "sink" and
      sink.asExpr() = call.getArgument(0)
    )
  }
}
module Flow = TaintTracking::Global<Config>;
import Flow::PathGraph

from Flow::PathNode source, Flow::PathNode sink
where Flow::flowPath(source, sink)
select sink.getNode(), source, sink, "Tainted data reaches this sink."
