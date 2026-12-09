/**
 * @name Get false successor of a condition
 * @description Reports a condition whose false successor reaches a branch containing hit().
 * @kind problem
 * @id java_metaop_391
 */
import java

from IfStmt i, ConditionNode c, ControlFlowNode f, MethodCall call
where
  c.getAstNode() = i.getCondition() and
  f = c.getAFalseSuccessor() and
  call.getMethod().hasName("hit") and
  call.getEnclosingCallable() = i.getEnclosingCallable() and
  call.getBasicBlock() = f.getBasicBlock()
select i, "The false successor of this condition reaches a branch containing hit()."
