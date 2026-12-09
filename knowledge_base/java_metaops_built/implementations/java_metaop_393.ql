/**
 * @name Statement on false branch
 * @description Reports statements reachable from the false branch of an if condition.
 * @kind problem
 * @id java_metaop_393
 */
import java

from IfStmt ifs, ConditionNode condition, ControlFlowNode start, ControlFlowNode target, Stmt stmt
where
  condition = ifs.getCondition().getControlFlowNode() and
  start = condition.getAFalseSuccessor() and
  target = start.getASuccessor*() and
  stmt = target.asStmt() and
  stmt != ifs
select stmt, "This statement is reached from the false branch of this if."

