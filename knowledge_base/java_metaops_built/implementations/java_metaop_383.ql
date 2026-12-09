/**
 * @name Get control-flow node for an expression
 * @description Gets the control-flow node corresponding to an expression.
 * @kind problem
 * @id java/get-control-flow-node-for-expression
 * @problem.severity recommendation
 */
import java

from Expr e
select e, "Control-flow node: " + e.getControlFlowNode().toString()
