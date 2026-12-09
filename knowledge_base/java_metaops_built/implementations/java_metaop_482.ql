/**
 * @name Local must-flow
 * @description Reports a direct local must-flow from a variable read to a local initializer.
 * @kind problem
 * @id java_metaop_482
 */
import java
import semmle.code.java.dataflow.DataFlow

from LocalVariableDecl yDecl, VarRead xRead, DataFlow::Node x, DataFlow::Node y
where
  yDecl.getInitializer() = xRead and
  x = DataFlow::exprNode(xRead) and
  y = DataFlow::exprNode(yDecl.getInitializer()) and
  DataFlow::localFlow(x, y)
select y, "Local flow from $@ is guaranteed here.", x, "source"
