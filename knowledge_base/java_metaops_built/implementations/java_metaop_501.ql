/**
 * @name Map value content flow to sink
 * @description Detects a method parameter stored as a Map value and later retrieved and passed to a sink.
 * @kind problem
 * @id java_metaop_501
 */
import java
import semmle.code.java.dataflow.TaintTracking

module MapValueConfig implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node source) {
    exists(Parameter p |
      p.getName() = "input" and
      source.asParameter() = p
    )
  }

  predicate isSink(DataFlow::Node sink) {
    exists(MethodCall call, Expr arg |
      call.getMethod().getName() = "sink" and
      arg = call.getArgument(_) and
      sink.asExpr() = arg
    )
  }

  predicate isAdditionalTaintStep(DataFlow::Node node1, DataFlow::Node node2) {
    exists(MethodCall put, MethodCall get |
      put.getMethod().getName() = "put" and
      put.getNumArgument() = 2 and
      get.getMethod().getName() = "get" and
      get.getNumArgument() = 1 and
      put.getQualifier() = get.getQualifier() and
      node1.asExpr() = put.getArgument(1) and
      node2.asExpr() = get
    )
  }
}

module MapValueFlow = TaintTracking::Global<MapValueConfig>;

from MapValueFlow::PathNode source, MapValueFlow::PathNode sink
where MapValueFlow::flowPath(source, sink)
select sink.getNode().asExpr(), "Map value from parameter input reaches this sink."

