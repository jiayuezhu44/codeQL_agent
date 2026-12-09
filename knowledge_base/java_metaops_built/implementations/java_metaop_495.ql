/**
 * @name Interprocedural argument-to-parameter flow
 * @description Reports non-constant actual arguments that flow into the target formal parameter across a resolved method call.
 * @kind problem
 * @problem.severity warning
 * @id java/metaop-495
 */

import java
import semmle.code.java.dataflow.DataFlow

/**
 * A non-constant actual argument considered as the source of the rule.
 */
class NonConstantActualArgument extends DataFlow::ExprNode {
  NonConstantActualArgument() {
    exists(Call call, int index |
      index >= 0 and
      this.asExpr() = call.getArgument(index) and
      not call.getArgument(index) instanceof CompileTimeConstantExpr
    )
  }
}

module ArgumentToParameterConfig implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node source) {
    source instanceof NonConstantActualArgument
  }

  predicate isSink(DataFlow::Node sink) {
    sink instanceof DataFlow::ParameterNode and
    sink.asParameter().hasName("p")
  }
}

module ArgumentToParameterFlow = DataFlow::Global<ArgumentToParameterConfig>;

from DataFlow::Node source, DataFlow::Node sink
where
  source instanceof NonConstantActualArgument and
  sink instanceof DataFlow::ParameterNode and
  ArgumentToParameterFlow::flow(source, sink)
select source.asExpr(),
  "This non-constant actual argument flows into formal parameter p across a call."
