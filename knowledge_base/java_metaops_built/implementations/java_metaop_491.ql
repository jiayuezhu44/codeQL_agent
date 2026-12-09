/**
 * @name Global flow through id to sink
 * @description Checks whether the argument passed to id flows to an argument passed to sink.
 * @kind problem
 * @problem.severity warning
 * @id java/global-flow-id-sink
 */

import java
import semmle.code.java.dataflow.DataFlow

module FlowConfig implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node source) {
    exists(MethodCall idCall |
      idCall.getMethod().hasName("id") and
      source = DataFlow::exprNode(idCall.getArgument(0))
    )
  }

  predicate isSink(DataFlow::Node sink) {
    exists(MethodCall sinkCall |
      sinkCall.getMethod().hasName("sink") and
      sink = DataFlow::exprNode(sinkCall.getArgument(0))
    )
  }
}

module Flow = DataFlow::Global<FlowConfig>;

from DataFlow::Node source, DataFlow::Node sink
where Flow::flow(source, sink)
select sink, "Value passed to id flows to this sink argument."

