/**
 * @name Conditional expression branches flow to result
 * @description Checks whether both branch values of a conditional expression flow to its result.
 * @kind problem
 * @id java/conditional-branches-flow-to-result
 * @problem.severity warning
 */
import java
import semmle.code.java.dataflow.DataFlow

from ConditionalExpr c
where
  c.getThen() instanceof VarRead and
  c.getElse() instanceof VarRead and
  DataFlow::localFlow(DataFlow::exprNode(c.getThen()), DataFlow::exprNode(c)) and
  DataFlow::localFlow(DataFlow::exprNode(c.getElse()), DataFlow::exprNode(c))
select c, "Both branch values flow to the conditional expression result."
