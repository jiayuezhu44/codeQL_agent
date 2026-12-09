/**
 * @name Target block post-dominates branch block
 * @description Reports when a later local declaration post-dominates branch block A.
 * @kind problem
 * @id java_metaop_424
 */
import java

from IfStmt branch, LocalVariableDeclStmt target
where
  target.getEnclosingCallable() = branch.getEnclosingCallable() and
  target.getLocation().getStartColumn() > branch.getLocation().getEndColumn() and
  exists(ControlFlowNode targetNode, ControlFlowNode branchNode |
    targetNode = target.getControlFlowNode() and
    branchNode = branch.getControlFlowNode() and
    postDominates(targetNode, branchNode)
  )
select branch, "A later block post-dominates this branch."
