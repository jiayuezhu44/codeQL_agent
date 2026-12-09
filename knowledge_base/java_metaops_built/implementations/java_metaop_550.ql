/**
 * @name IOException caught locally
 * @description Reports a thrown IOException when a compatible catch clause handles it in the same callable.
 * @kind problem
 * @id java_metaop_550
 */

import java

from ThrowStmt ts, Callable callable, CatchClause cc, RefType thrownType, RefType caughtType
where
  ts.getThrownExceptionType() = thrownType and
  thrownType.hasQualifiedName("java.io", "IOException") and
  callable = ts.getEnclosingCallable() and
  cc.getEnclosingCallable() = callable and
  caughtType = cc.getACaughtType() and
  thrownType.getASupertype*() = caughtType
select ts, "This IOException is caught locally."
