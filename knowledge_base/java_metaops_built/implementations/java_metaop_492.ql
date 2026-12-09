/**
 * @id java_metaop_492
 * @kind path-problem
 * @problem.severity warning
 */

import java
import semmle.code.java.dataflow.DataFlow

module GlobalFlowConfig implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node source) {
    exists(Parameter p |
      p.getName() = "input" and
      source.asParameter() = p
    )
  }

  predicate isSink(DataFlow::Node sink) {
    exists(MethodCall call |
      call.getMethod().getName() = "sink" and
      sink.asExpr() = call.getArgument(0)
    )
  }
}

module GlobalFlow = DataFlow::Global<GlobalFlowConfig>;

import GlobalFlow::PathGraph

from GlobalFlow::PathNode source, GlobalFlow::PathNode sink
where GlobalFlow::flowPath(source, sink)
select sink.getNode(), source, sink, "Global data flow from $@.", source.getNode(), "input"
