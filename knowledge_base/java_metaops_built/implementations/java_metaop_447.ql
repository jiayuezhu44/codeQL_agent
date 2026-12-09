/**
 * @name Definition reaches use
 * @description Reports a read of a local variable that may consume its initial definition before any intervening write.
 * @kind problem
 * @id java_metaop_447
 */
import java

from LocalVariableDeclExpr def, VarRead use
where
  use.getVariable() = def.getVariable() and
  def.getEnclosingCallable() = use.getEnclosingCallable() and
  def.getControlFlowNode().getASuccessor*() = use.getControlFlowNode() and
  not exists(VarWrite write |
    write.getVariable() = def.getVariable() and
    def.getControlFlowNode().getASuccessor*() = write.getControlFlowNode() and
    write.getControlFlowNode().getASuccessor*() = use.getControlFlowNode()
  )
select use, "Definition of this variable reaches this use."

