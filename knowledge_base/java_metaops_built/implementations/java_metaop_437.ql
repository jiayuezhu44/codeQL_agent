/**
 * @name True branch edge dominates the target block
 * @description Reports the target declaration when its basic block is dominated by the true branch edge of an if statement.
 * @kind problem
 * @problem.severity warning
 * @precision high
 * @id java/metaop-437
 */

import java
import codeql.controlflow.SuccessorType

from
  IfStmt condition, LocalVariableDeclExpr target, ConditionNode conditionNode, ControlFlowNode targetNode,
  SuccessorType trueEdge
where
  conditionNode.getAstNode() = condition.getCondition() and
  targetNode.asExpr() = target and
  target.getName() = "y" and
  conditionNode.getASuccessor(trueEdge) = conditionNode.getATrueSuccessor() and
  conditionNode.getBasicBlock().edgeDominates(targetNode.getBasicBlock(), trueEdge)
select target,
  "The true branch of this if statement dominates the basic block containing this target."
