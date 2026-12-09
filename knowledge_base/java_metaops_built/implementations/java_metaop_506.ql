/**
 * @name Fluent setter returns its receiver
 * @description A fluent set method should return the receiver object.
 * @kind problem
 * @id java_metaop_506
 */
import java

from Method m, ReturnStmt ret, Expr returned
where
  m.getName() = "set" and
  ret.getEnclosingCallable() = m and
  returned = ret.getExpr() and
  returned instanceof ThisAccess
select m, "This set method returns its receiver."
