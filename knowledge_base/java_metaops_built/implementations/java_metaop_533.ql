/**
 * @name Taint through value-preserving method
 * @description Reports a sink argument reached from a method parameter through a value-preserving method.
 * @kind problem
 * @id java_metaop_533
 */
import java
import semmle.code.java.dataflow.DataFlow
import semmle.code.java.dataflow.TaintTracking

class IdentityMethod extends TaintTracking::ValuePreservingMethod {
  IdentityMethod() {
    this.getName() = "id" and this.getNumberOfParameters() = 1
  }

  override predicate returnsValue(int arg) {
    arg = 0
  }
}

module IdentityToSinkConfig implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node source) {
    exists(IdentityMethod id, Parameter p |
      p = id.getParameter(0) and source.asParameter() = p
    )
  }

  predicate isSink(DataFlow::Node sink) {
    exists(MethodCall call |
      call.getMethod().hasName("sink") and
      sink.asExpr() = call.getArgument(0)
    )
  }
}

module IdentityToSinkFlow = DataFlow::Global<IdentityToSinkConfig>;

from DataFlow::Node sink
where IdentityToSinkFlow::flow(_, sink)
select sink.asExpr(), "A parameter value reaches this sink through a value-preserving method."
