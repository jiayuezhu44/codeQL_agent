/**
 * @name Two synchronized blocks use the same lock
 * @description Finds distinct synchronized blocks in one callable that use the same local lock variable.
 * @kind problem
 * @problem.severity warning
 * @id java_metaop_561
 */

import java

from SynchronizedStmt first, SynchronizedStmt second, VarAccess firstLock, VarAccess secondLock
where
  first != second and
  first.getEnclosingCallable() = second.getEnclosingCallable() and
  first.getExpr() = firstLock and
  second.getExpr() = secondLock and
  firstLock.getVariable() = secondLock.getVariable()
select first, "Another synchronized block in this callable uses the same lock."
