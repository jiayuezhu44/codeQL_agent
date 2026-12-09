/**
 * @name StringBuilder content reaches a sink
 * @description Detect input parameter taint flowing through StringBuilder to a sink.
 * @kind problem
 * @id java_metaop_504
 */
import java
import semmle.code.java.dataflow.TaintTracking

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

module Flow = TaintTracking::Global<Config>;

from DataFlow::Node source, DataFlow::Node sink
where Flow::flow(source, sink)
select sink.asExpr(), "StringBuilder content derived from input reaches this sink."

