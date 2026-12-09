/**
 * @name Get ultimate definition of SSA variable
 * @description Reports the last local variable write that reaches a subsequent read.
 * @kind problem
 * @id java_metaop_445
 */
import java

from VarRead read, VarWrite write
where write.getVariable() = read.getVariable() and
  write.getEnclosingCallable() = read.getEnclosingCallable() and
  write.getControlFlowNode().getASuccessor*() = read.getControlFlowNode()
select write, "This write is the final definition reaching the read."
