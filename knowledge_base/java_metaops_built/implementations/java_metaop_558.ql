/**
 * @name Thrown exception assignable to catch type
 * @description A thrown exception type is assignable to a catch type.
 * @kind problem
 * @problem.severity warning
 * @id java/throw-catch-type-compatibility
 */
import java

from ThrowStmt ts, CatchClause cc, Expr thrown, RefType thrownType, RefType caughtType
where
  ts.getExpr() = thrown and
  thrownType = thrown.getType() and
  cc.getACaughtType() = caughtType and
  ts.getEnclosingStmt*() = cc.getEnclosingStmt() and
  thrownType.getASupertype*() = caughtType
select cc, "Thrown exception type " + thrownType.getName() + " is assignable to catch type " + caughtType.getName() + "."
