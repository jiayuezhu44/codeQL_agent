/**
 * @name Field write-to-read flow reaches sink
 * @description Detects parameter values that flow through a field into a sink.
 * @kind problem
 * @problem.severity warning
 * @id java_metaop_498
 */

import java
import semmle.code.java.dataflow.DataFlow

module Config implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node source) {
    exists(Parameter p |
      p.getName() = "input" and
      source.asParameter() = p
    )
  }

  predicate isSink(DataFlow::Node sink) {
    exists(MethodCall call |
      call.getMethod().getName() = "sink" and
      sink.asExpr() = call.getArgument(0)
    )
  }
}

module Flow = DataFlow::Global<Config>;

from DataFlow::Node source, DataFlow::Node sink
where Flow::flow(source, sink)
select sink, "Parameter value flows to this sink."

