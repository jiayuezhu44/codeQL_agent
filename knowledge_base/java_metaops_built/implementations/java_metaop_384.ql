/**
 * @name Get the basic block of x++
 * @description Associates each post-increment expression with its containing basic block.
 * @kind problem
 * @id java_metaop_384
 */
import java
import semmle.code.java.controlflow.BasicBlocks

from ExprStmt stmt, PostIncExpr inc, BasicBlock block
where stmt.getExpr() = inc and block = inc.getControlFlowNode().getBasicBlock()
select stmt, "Basic block: " + block.toString()
