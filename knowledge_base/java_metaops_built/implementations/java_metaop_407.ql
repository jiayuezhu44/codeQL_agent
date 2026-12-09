/**
 * @name Check required between declarations
 * @description Reports a check declaration that every control-flow path from a to b passes through.
 * @kind problem
 * @id java_metaop_407
 */
import java

from LocalVariableDeclExpr aExpr, LocalVariableDeclExpr checkExpr, LocalVariableDeclExpr bExpr,
     LocalVariableDecl aDecl, LocalVariableDecl checkDecl, LocalVariableDecl bDecl,
     IntegerLiteral aValue, IntegerLiteral checkValue, IntegerLiteral bValue,
     ControlFlowNode aNode, ControlFlowNode checkNode, ControlFlowNode bNode
where
  aDecl = aExpr.getVariable() and checkDecl = checkExpr.getVariable() and bDecl = bExpr.getVariable() and
  aDecl.getName() = "a" and checkDecl.getName() = "check" and bDecl.getName() = "b" and
  aDecl.getInitializer() = aValue and aValue.getValue() = "1" and
  checkDecl.getInitializer() = checkValue and checkValue.getValue() = "2" and
  bDecl.getInitializer() = bValue and bValue.getValue() = "3" and
  aNode = aExpr.getControlFlowNode() and checkNode = checkExpr.getControlFlowNode() and
  bNode = bExpr.getControlFlowNode() and
  aNode.getEnclosingCallable() = checkNode.getEnclosingCallable() and
  checkNode.getEnclosingCallable() = bNode.getEnclosingCallable() and
  aNode.dominates(checkNode) and checkNode.dominates(bNode)
select checkExpr, "This declaration is required on every control-flow path from a to b."
