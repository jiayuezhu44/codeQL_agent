/**
 * @name Check one-step local taint flow to returned concatenation
 * @description Reports a returned string concatenation when a read of parameter input locally taints it in one step.
 * @kind problem
 * @id java_metaop_521
 */
import java
import semmle.code.java.dataflow.TaintTracking

from Method m, Parameter p, ReturnStmt r, AddExpr a, VarAccess read
where
  p = m.getAParameter() and p.getName() = "input" and
  r.getEnclosingCallable() = m and a = r.getExpr() and
  read = p.getAnAccess() and
  TaintTracking::localTaintStep(DataFlow::exprNode(read), DataFlow::exprNode(a))
select a, "Parameter input locally taints this returned concatenation in one step."
