/** @name Switch selector references first parameter
 * @description Reports a switch whose selector reads the first parameter of its enclosing callable.
 * @kind problem
 * @id java_metaop_254
 */
import java

from SwitchStmt s, Callable c, Parameter p, VarAccess v
where
  c = s.getEnclosingCallable() and
  p = c.getParameter(0) and
  s.getExpr().getAChildExpr*() = v and
  v.getVariable() = p and
  v.isVarRead()
select s, "Switch selector references the first parameter."
