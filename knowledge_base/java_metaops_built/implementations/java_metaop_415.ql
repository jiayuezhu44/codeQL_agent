/**
 * @name Get control-flow nodes in a basic block
 * @description Finds control-flow nodes for declarations of a=1 and b=2 in the same basic block.
 * @kind problem
 * @id java_metaop_415
 */
import java

from ControlFlowNode aNode, ControlFlowNode bNode, LocalVariableDeclExpr aDecl, LocalVariableDeclExpr bDecl
where
  aNode.getAstNode() = aDecl and
  bNode.getAstNode() = bDecl and
  aDecl.getVariable().getName() = "a" and
  aDecl.getInit().(IntegerLiteral).getValue() = "1" and
  bDecl.getVariable().getName() = "b" and
  bDecl.getInit().(IntegerLiteral).getValue() = "2" and
  aNode.getBasicBlock() = bNode.getBasicBlock() and
  aDecl.getEnclosingCallable() = bDecl.getEnclosingCallable()
select aNode, "Control-flow node for a=1 shares a basic block with b=2."
