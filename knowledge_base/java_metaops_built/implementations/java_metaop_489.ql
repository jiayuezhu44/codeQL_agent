/**
 * @name Global data flow barrier
 * @description Defines a global data-flow barrier for C.sanitize results.
 * @kind problem
 * @id java/metaop-489
 */
import java
import semmle.code.java.dataflow.DataFlow
import semmle.code.java.dataflow.TaintTracking

module BarrierConfig implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node source) { none() }

  predicate isSink(DataFlow::Node sink) {
    exists(MethodCall call |
      call.getMethod().getName() = "sink" and
      sink.asExpr() = call.getArgument(_)
    )
  }

  predicate isBarrier(DataFlow::Node node) {
    exists(MethodCall call |
      call.getMethod().getName() = "sanitize" and
      call.getMethod().getDeclaringType().getName() = "C" and
      node.asExpr() = call
    )
  }
}

module BarrierFlow = TaintTracking::Global<BarrierConfig>;

from DataFlow::Node node
where BarrierConfig::isBarrier(node)
select node.asExpr(), "C.sanitize result barrier"

