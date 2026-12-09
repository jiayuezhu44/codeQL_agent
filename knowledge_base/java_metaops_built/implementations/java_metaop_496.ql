/**
 * @name Interprocedural return-to-call flow
 * @description Detects calls whose result may carry an argument through a callee parameter and return.
 * @kind problem
 * @id java_metaop_496
 */
import java
import semmle.code.java.dataflow.DataFlow

module ReturnToCallConfig implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node source) {
    exists(Parameter p | source.asParameter() = p)
  }
  predicate isSink(DataFlow::Node sink) {
    exists(ReturnStmt ret | sink.asExpr() = ret.getExpr())
  }
}
module ReturnToCallFlow = DataFlow::Global<ReturnToCallConfig>;

from Call call, Method m, Parameter p, DataFlow::Node source, DataFlow::Node sink
where
  call.getCallee() = m and p.getCallable() = m and
  source.asParameter() = p and ReturnToCallFlow::flow(source, sink) and
  exists(ReturnStmt ret |
    sink.asExpr() = ret.getExpr() and ret.getEnclosingCallable() = m
  )
select call, "The result of this call may carry an argument through the callee's return value."
