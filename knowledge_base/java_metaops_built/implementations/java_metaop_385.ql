/**
 * @name Get basic block of an expression
 * @description Reports each expression with its corresponding control-flow node and basic block.
 * @kind problem
 * @id java_metaop_385
 */
import java

from Expr e, ControlFlowNode node, BasicBlock block
where node = e.getControlFlowNode() and block = node.getBasicBlock()
select e, "Expression belongs to this basic block: " + block.toString()
