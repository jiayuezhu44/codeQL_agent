/**
 * @name Check whether exception is checked
 * @description Identifies checked exception types thrown by a throw statement.
 * @kind problem
 * @id java/metaop556
 * @problem.severity warning
 */

import java

from ThrowStmt throwStmt, Expr thrownExpr, RefType thrownType
where
  thrownExpr = throwStmt.getExpr() and
  thrownType = thrownExpr.getType() and
  thrownType.getASupertype*().hasQualifiedName("java.lang", "Exception") and
  not thrownType.getASupertype*().hasQualifiedName("java.lang", "RuntimeException") and
  not thrownType.getASupertype*().hasQualifiedName("java.lang", "Error")
select thrownExpr, "Checked exception type."
