/**
 * @name Value guard controls a node
 * @description Reports a node executed under the true branch of a value comparison.
 * @kind problem
 * @problem.severity warning
 * @id java/value-guard-controls-node
 */
import java

from IfStmt guard, GreaterThanComparison comparison, LocalVariableDeclStmt node,
  ConditionNode condition, ControlFlowNode branch, ControlFlowNode target
where
  comparison = guard.getCondition() and
  condition.getCondition() = comparison and
  branch = condition.getATrueSuccessor() and
  target = node.getControlFlowNode() and
  branch.getEnclosingCallable() = target.getEnclosingCallable() and
  branch.getASuccessor*() = target
select node, "This node is controlled by the true branch of a value comparison."

