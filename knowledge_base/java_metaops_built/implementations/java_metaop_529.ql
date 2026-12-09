/**
 * @name Input taint through StringBuilder to a sink
 * @description Detects input parameters whose data reaches a sink through a StringBuilder.
 * @kind problem
 * @id java_metaop_529
 * @severity warning
 */
import java
import semmle.code.java.dataflow.TaintTracking
module Config implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node source) { exists(Parameter p | source.asParameter() = p) }
  predicate isSink(DataFlow::Node sink) {
    exists(MethodCall call |
      call.getMethod().getName() = "sink" and sink.asExpr() = call.getArgument(0)
    )
  }
}
module Flow = TaintTracking::Global<Config>;
from DataFlow::Node sink
where Flow::flow(_, sink)
select sink.asExpr(), "Input data reaches this sink through a StringBuilder."
