/**
 * @name Tainted args[0] reaches sink
 * @description Detects taint from the first args element reaching sink.
 * @kind path-problem
 * @problem.severity warning
 * @id java/args-to-sink
 */

import java
import semmle.code.java.dataflow.TaintTracking
import semmle.code.java.dataflow.DataFlow

module Config implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node source) {
    exists(Parameter p, ArrayAccess access |
      p.getName() = "args" and
      access.getArray() = p.getAnAccess() and
      access.getIndexExpr().toString() = "0" and
      source.asExpr() = access
    )
  }

  predicate isSink(DataFlow::Node sink) {
    exists(MethodCall call, Expr argument |
      call.getMethod().getName() = "sink" and
      argument = call.getAnArgument() and
      sink.asExpr() = argument
    )
  }
}

module Flow = TaintTracking::Global<Config>;
import Flow::PathGraph

from Flow::PathNode source, Flow::PathNode sink
where Flow::flowPath(source, sink)
select sink.getNode(), source, sink, "Tainted data from args[0] reaches sink."
