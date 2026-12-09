/**
 * @name Global data-flow sink in C.sink
 * @description Defines the first argument of C.sink in m as a global data-flow sink.
 * @kind problem
 * @id java_metaop_488
 */

import java
import semmle.code.java.dataflow.DataFlow

module SinkConfig implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node source) { none() }

  predicate isSink(DataFlow::Node sink) {
    exists(MethodCall call |
      call.getMethod().hasName("sink") and
      call.getMethod().getDeclaringType().hasName("C") and
      call.getEnclosingCallable().hasName("m") and
      sink.asExpr() = call.getArgument(0)
    )
  }
}

from DataFlow::Node sink
where SinkConfig::isSink(sink)
select sink, "Global data-flow sink"
