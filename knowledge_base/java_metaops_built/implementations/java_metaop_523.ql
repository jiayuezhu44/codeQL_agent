/**
 * @name Additional local taint step in initializer
 * @description Finds transformed local initializers that propagate a read value as taint.
 * @kind problem
 * @id java_metaop_523
 */
import java

from LocalVariableDecl d, Expr init, AddExpr add, VarRead read
where
  init = d.getInitializer() and
  add = init and
  read.getParent*() = add
select add, "This transformed initializer propagates taint from a value it reads."
