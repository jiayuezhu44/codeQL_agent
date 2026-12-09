/**
 * @id java_metaop_468.local-flow
 * @kind problem
 * @problem.severity warning
 * @description Check local data flow from integer literal 1 through x and y to z
 */
import java
import semmle.code.java.dataflow.DataFlow

from LocalVariableDecl xDecl, LocalVariableDecl yDecl, LocalVariableDecl zDecl,
     IntegerLiteral source
where
  source.getValue() = "1" and
  DataFlow::localFlow(DataFlow::exprNode(source), DataFlow::exprNode(xDecl.getInitializer())) and
  DataFlow::localFlow(DataFlow::exprNode(xDecl.getInitializer()), DataFlow::exprNode(yDecl.getInitializer())) and
  DataFlow::localFlow(DataFlow::exprNode(yDecl.getInitializer()), DataFlow::exprNode(zDecl.getInitializer())) and
  xDecl.getName() = "x" and
  yDecl.getName() = "y" and
  zDecl.getName() = "z"
select zDecl, "A value from the integer literal 1 flows through x and y to z."
