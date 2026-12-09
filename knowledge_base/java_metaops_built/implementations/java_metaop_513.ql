/**
 * @name Bridge flow state transition
 * @description Tracks raw values through bridge calls and reports the encoded result.
 * @kind problem
 * @id java_metaop_513
 */
import java
import semmle.code.java.dataflow.TaintTracking
import semmle.code.java.dataflow.DataFlow

module BridgeConfig implements DataFlow::StateConfigSig {
  class FlowState extends string {
    FlowState() { this = "raw" or this = "encoded" }
  }

  predicate isSource(DataFlow::Node source, FlowState state) {
    exists(MethodCall call |
      call.getMethod().getName() = "bridge" and
      source = DataFlow::exprNode(call.getArgument(0)) and state = "raw"
    )
  }

  predicate isSink(DataFlow::Node sink, FlowState state) {
    exists(MethodCall call |
      call.getMethod().getName() = "bridge" and
      sink = DataFlow::exprNode(call) and state = "encoded"
    )
  }

  predicate isAdditionalFlowStep(DataFlow::Node node1, FlowState state1, DataFlow::Node node2, FlowState state2) {
    exists(MethodCall call |
      call.getMethod().getName() = "bridge" and
      node1 = DataFlow::exprNode(call.getArgument(0)) and state1 = "raw" and
      node2 = DataFlow::exprNode(call) and state2 = "encoded"
    )
  }

  predicate isBarrier(DataFlow::Node node, FlowState state) { none() }
  predicate isBarrierOut(DataFlow::Node node, FlowState state) { none() }
  predicate observeDiffInformedIncrementalMode(DataFlow::Node node, FlowState state) { none() }
}
module BridgeFlow = TaintTracking::GlobalWithState<BridgeConfig>;

from DataFlow::Node target
where BridgeConfig::isSink(target, "encoded")
select target, "Bridge result is encoded."
