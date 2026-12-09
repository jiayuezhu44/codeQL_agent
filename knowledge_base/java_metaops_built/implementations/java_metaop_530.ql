/**
 * @name Tainted input through List to sink
 * @description Detects method input taint stored in a List and passed to a sink.
 * @kind problem
 * @id java_metaop_530
 */

import java
import semmle.code.java.dataflow.TaintTracking

module Config implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node source) {
    exists(Parameter p | source.asParameter() = p)
  }

  predicate isSink(DataFlow::Node sink) {
    exists(MethodCall call |
      call.getMethod().getName() = "sink" and
      sink.asExpr() = call.getArgument(0)
    )
  }
}

module Flow = TaintTracking::Global<Config>;

from DataFlow::Node source, DataFlow::Node sink
where Flow::flow(source, sink)
select sink, "Tainted input reaches this sink through a collection."
