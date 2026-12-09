/**
 * @name Statement on true branch
 * @description Reports statements controlled by the true outcome of a condition.
 * @kind problem
 * @id java_metaop_392
 */
import java

from IfStmt i, Stmt s, ConditionNode c, ControlFlowNode t, ControlFlowNode n
where
  c.getCondition() = i.getCondition() and
  t = c.getATrueSuccessor() and
  n = s.getControlFlowNode() and
  t.dominates(n) and
  s.getEnclosingCallable() = i.getEnclosingCallable() and
  s != i
select s, "Statement is on the true branch of a condition."
