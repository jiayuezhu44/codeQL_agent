/**
 * @id java_metaop_497
 * @kind problem
 * @problem.severity warning
 */
import java
import semmle.code.java.dataflow.DataFlow

from Constructor c, Parameter p, FieldWrite w, DataFlow::Node source, DataFlow::Node sink
where
  p.getCallable() = c and
  w.getEnclosingCallable() = c and
  w.getField().getDeclaringType() = c.getDeclaringType() and
  w.isOwnFieldAccess() and
  source.asParameter() = p and
  sink.asExpr() = w.getASource() and
  DataFlow::localFlow(source, sink)
select w, "Constructor parameter value flows into this object's field."
