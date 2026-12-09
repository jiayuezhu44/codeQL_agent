/**
 * @name Additional bridge flow
 * @description Defines an additional global flow step from argument 0 to the result of C.bridge calls in m.
 * @kind problem
 * @id java_metaop_490
 * @problem.severity warning
 */
import java
import semmle.code.java.dataflow.DataFlow

module BridgeConfig implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node source) { none() }

  predicate isSink(DataFlow::Node sink) { none() }

  predicate isAdditionalFlowStep(DataFlow::Node node1, DataFlow::Node node2) {
    exists(MethodCall call |
      call.getMethod().hasQualifiedName("", "C", "bridge") and
      call.getEnclosingCallable().getName() = "m" and
      node1 = DataFlow::exprNode(call.getArgument(0)) and
      node2 = DataFlow::exprNode(call)
    )
  }
}

module BridgeFlow = DataFlow::Global<BridgeConfig>;

from MethodCall call
where
  call.getMethod().hasQualifiedName("", "C", "bridge") and
  call.getEnclosingCallable().getName() = "m"
select call, "Additional flow step."
