/**
 * @kind problem
 * @id java_metaop_528
 */
import java
import semmle.code.java.dataflow.DataFlow
import semmle.code.java.dataflow.TaintTracking

module InputConfig implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node source) {
    exists(Parameter p |
      source.asExpr() = p.getAnAccess()
    )
  }

  predicate isSink(DataFlow::Node sink) {
    exists(AddExpr add |
      sink.asExpr() = add
    )
  }
}

module Taint = TaintTracking::Global<InputConfig>;

from DataFlow::Node source, DataFlow::Node sink
where Taint::flow(source, sink)
select sink.asExpr(), "Input taint reaches this string concatenation."
