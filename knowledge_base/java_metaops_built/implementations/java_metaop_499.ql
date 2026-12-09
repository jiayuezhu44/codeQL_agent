/**
 * @name Input stored in array reaches sink
 * @description Detects input written to an array and later read into a sink across methods.
 * @kind problem
 * @id java_metaop_499
 */
import java
import semmle.code.java.dataflow.TaintTracking

module Config implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node source) {
    exists(Parameter p | source = DataFlow::parameterNode(p))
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
select sink, "Input reaches this sink through an array element."

