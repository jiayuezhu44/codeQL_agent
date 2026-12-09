/**
 * @name Get one local data-flow successor
 * @description Reports a local use reached from a local variable initializer.
 * @kind problem
 * @id java/metaop/469
 * @problem.severity warning
 */

import java
import semmle.code.java.dataflow.DataFlow

from LocalVariableDecl decl, Expr init, Expr use
where
  init = decl.getInitializer() and
  DataFlow::localFlow(DataFlow::exprNode(init), DataFlow::exprNode(use)) and
  use != init
select use, "Local data-flow successor of this initializer."

