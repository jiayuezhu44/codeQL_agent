/**
 * @name Definition dominates use
 * @description Checks whether a local variable definition dominates a later use.
 * @kind problem
 * @id java/definition-dominates-use
 * @problem.severity recommendation
 */
import java

from VarRead use, LocalVariableDeclExpr def, LocalVariableDecl v, ControlFlowNode defNode, ControlFlowNode useNode
where
  v = def.getVariable() and
  use.getVariable() = v and
  def.getEnclosingCallable() = use.getEnclosingCallable() and
  defNode = def.getControlFlowNode() and
  useNode = use.getControlFlowNode() and
  defNode.dominates(useNode) and
  not exists(VarWrite write |
    write.getVariable() = v and
    write.getEnclosingCallable() = use.getEnclosingCallable() and
    defNode.getASuccessor+() = write.getControlFlowNode() and
    write.getControlFlowNode().getASuccessor*() = useNode
  )
select use, "This use of $@ is dominated by its definition.", def, "definition"
