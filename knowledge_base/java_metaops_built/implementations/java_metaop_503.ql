/**
 * @name Stream value propagation to sink
 * @description Detects a parameter flowing through Stream.of(...).findFirst().orElse("") to a sink.
 * @kind problem
 * @id java_metaop_503
 */
import java
import semmle.code.java.dataflow.DataFlow
import semmle.code.java.dataflow.TaintTracking

module Config implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node source) {
    exists(Parameter p | source.asExpr() = p.getAnAccess())
  }

  predicate isSink(DataFlow::Node sink) {
    exists(MethodCall call, Expr arg |
      call.getMethod().hasName("sink") and
      arg = call.getArgument(0) and
      sink.asExpr() = arg
    )
  }

  predicate isAdditionalFlowStep(DataFlow::Node node1, DataFlow::Node node2) {
    none()
  }
}

module Flow = TaintTracking::Global<Config>;

from Flow::PathNode source, Flow::PathNode sink
where Flow::flowPath(source, sink)
select sink.getNode(), "Parameter value reaches sink through stream propagation."

