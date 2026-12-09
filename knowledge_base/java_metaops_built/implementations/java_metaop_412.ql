/**
 * @name Get guard directly controlling a node
 * @description Reports an if-condition that directly controls execution of a local variable declaration.
 * @kind problem
 * @id java/metaop/412
 * @problem.severity warning
 */
import java

from IfStmt guard, LocalVariableDeclStmt target, ConditionNode condition, ControlFlowNode targetNode
where
  condition.getCondition() = guard.getCondition() and
  targetNode = target.getControlFlowNode() and
  condition.getATrueSuccessor().dominates(targetNode)
select guard.getCondition(), "This condition controls the declaration."
