/**
 * @name Reachable target call
 * @description Reports target() expression statements reachable from method m under literal conditions.
 * @kind problem
 * @id java_metaop_396
 */
import java

from Method m, ExprStmt stmt, MethodCall call
where
  m.getName() = "m" and
  call.getMethod().getName() = "target" and
  stmt.getExpr() = call and
  call.getEnclosingCallable() = m and
  not exists(IfStmt branch |
    branch.getCondition() instanceof BooleanLiteral and
    branch.getCondition().(BooleanLiteral).getValue() = "false" and
    branch.getThen() = stmt.getParent*()
  )
select stmt, "This target() call is reachable from m."
