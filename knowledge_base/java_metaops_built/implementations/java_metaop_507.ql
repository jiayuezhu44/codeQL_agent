/**
 * @name Value-preserving parameter-to-return method
 * @description Finds methods that return a value derived from one of their parameters.
 * @kind problem
 * @id java/value-preserving-parameter-to-return
 * @problem.severity recommendation
 */

import java
import semmle.code.java.dataflow.DataFlow

from Method m, Parameter p, ReturnStmt r
where
  p.getCallable() = m and
  r.getEnclosingCallable() = m and
  DataFlow::localFlow(DataFlow::parameterNode(p), DataFlow::exprNode(r.getExpr()))
select m, "This method returns a value derived from parameter " + p.getName()
