/**
 * @name Explain global source-to-sink data flow
 * @description Reports configured input values that flow through intermediate values to a sink.
 * @kind path-problem
 * @problem.severity warning
 * @id java_metaop_514
 */

import java
import semmle.code.java.dataflow.DataFlow

module FlowConfig implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node source) {
    exists(Parameter p | p.getName() = "input" and source.asParameter() = p)
  }

  predicate isSink(DataFlow::Node sink) {
    exists(MethodCall call |
      call.getMethod().getName() = "sink" and
      call.getNumArgument() > 0 and
      sink.asExpr() = call.getArgument(0)
    )
  }
}

module Flow = DataFlow::Global<FlowConfig>;

import Flow::PathGraph

from Flow::PathNode source, Flow::PathNode sink
where Flow::flowPath(source, sink)
select sink.getNode(), source, sink, "Input data flows to this sink from $@.",
  source.getNode(), "input"
