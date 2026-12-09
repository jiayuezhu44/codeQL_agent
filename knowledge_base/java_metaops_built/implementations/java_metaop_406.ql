/**
 * @name Get loop exit CFG node
 * @description Identifies the control-flow node for a while loop that exits to the following code.
 * @kind problem
 * @id java_metaop_406
 */
import java

from WhileStmt loop, ControlFlowNode exitNode
where
  exitNode = loop.getCondition().getBasicBlock().getANode()
select exitNode, "Loop exit CFG node flows to the statement after the loop."
