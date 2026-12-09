/**
 * @name If condition references a callable parameter
 * @description Reports a parameter reference used in an if condition.
 * @kind problem
 * @id java_metaop_251
 */
import java

from IfStmt stmt, VarAccess ref, Parameter param
where
  ref = stmt.getCondition().getAChildExpr*() and
  ref = param.getAnAccess() and
  ref.getVariable() = param and
  param.getName() = "a" and
  param.getCallable() = stmt.getEnclosingCallable()
select ref, "If condition references parameter " + param.getName()
