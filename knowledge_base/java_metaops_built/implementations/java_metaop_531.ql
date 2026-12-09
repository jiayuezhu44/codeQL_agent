/**
 * @name Tainted input through array element
 * @description Detects input-derived values passed to a sink after array storage and read.
 * @kind problem
 * @id java_metaop_531
 */
import java
import semmle.code.java.dataflow.TaintTracking

module Config implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node source) {
    exists(Parameter p | source.asParameter() = p and p.getName() = "input")
  }

  predicate isSink(DataFlow::Node sink) {
    exists(MethodCall call |
      call.getMethod().getName() = "sink" and
      sink.asExpr() = call.getArgument(0)
    )
  }
}

module Flow = TaintTracking::Global<Config>;

from DataFlow::Node sink
where Flow::flowTo(sink)
select sink, "Input taint reaches this sink through an array element."
