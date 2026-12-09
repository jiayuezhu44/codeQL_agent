/**
 * @name Getter setter value flow
 * @description Detects values passed to a setter that flow through a getter to a sink.
 * @kind problem
 * @id java_metaop_505
 */
import java
import semmle.code.java.dataflow.DataFlow

module GetterSetterFlowConfig implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node source) {
    exists(MethodCall setter |
      setter.getMethod().getName() = "set" and
      source.asExpr() = setter.getArgument(0)
    )
  }

  predicate isSink(DataFlow::Node sink) {
    exists(MethodCall sinkCall |
      sinkCall.getMethod().getName() = "sink" and
      sink.asExpr() = sinkCall.getArgument(0)
    )
  }
}

module GetterSetterFlow = DataFlow::Global<GetterSetterFlowConfig>;

from DataFlow::Node source, DataFlow::Node sink
where GetterSetterFlow::flow(source, sink)
select sink.asExpr(), "Setter argument flows to this sink."
