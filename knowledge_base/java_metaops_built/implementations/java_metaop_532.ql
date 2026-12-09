/**
 * @name Taint propagated through a field to a sink
 * @description Detects input parameters that reach a sink through a field.
 * @kind problem
 * @id java_metaop_532
 */
import java
import semmle.code.java.dataflow.TaintTracking

module Config implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node source) {
    exists(Parameter p | source.asParameter() = p)
  }

  predicate isSink(DataFlow::Node sink) {
    exists(MethodCall call, Expr arg |
      call.getMethod().hasName("sink") and
      arg = call.getArgument(_) and
      sink.asExpr() = arg
    )
  }
}

module Flow = TaintTracking::Global<Config>;

from DataFlow::Node source, DataFlow::Node sink
where Flow::flow(source, sink)
select sink, "Input reaches this sink through a field."
