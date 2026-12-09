/**
 * @id java_metaop_470.local_flow_predecessor
 * @kind problem
 * @problem.severity recommendation
 */
import java
import semmle.code.java.dataflow.DataFlow

from VarAccess use, Expr predecessor
where
  DataFlow::localExprFlow(predecessor, use) and
  predecessor != use and
  predecessor.getEnclosingCallable() = use.getEnclosingCallable()
select use, "This variable use has a local data-flow predecessor."
