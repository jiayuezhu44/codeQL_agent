/**
 * @name Optional propagation
 * @description Detect parameter flow to sink.
 * @kind problem
 * @problem.severity warning
 * @id java_metaop_502
 */
import java
import semmle.code.java.dataflow.TaintTracking
module Config implements DataFlow::ConfigSig {
 predicate isSource(DataFlow::Node n) { exists(Parameter p | n.asParameter() = p) }
 predicate isSink(DataFlow::Node n) { exists(MethodCall c | c.getMethod().hasName("sink") and n.asExpr() = c.getArgument(0)) }
}
module Flow = TaintTracking::Global<Config>;
from DataFlow::Node s, DataFlow::Node t
where Flow::flow(s,t)
select t, "Parameter reaches sink through Optional flow."

