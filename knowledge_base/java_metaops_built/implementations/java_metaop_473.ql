/**
 * @name Local initializer value flows to a later read
 * @description Reports a local variable read that receives a local initializer's value.
 * @kind problem
 * @id java/metaop-473
 * @severity recommendation
 */
import java
import semmle.code.java.dataflow.DataFlow

from LocalVariableDecl v, Expr init, VarRead read
where
  init = v.getInitializer() and
  read.getVariable() = v and
  DataFlow::localExprFlow(init, read)
select read, "This read receives the value initialized here."

