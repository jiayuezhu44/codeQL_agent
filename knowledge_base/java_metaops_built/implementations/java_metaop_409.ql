/**
 * @id java_metaop_409
 * @name Finally executes on exceptional path
 * @description Check finally execution on a path
 * @kind problem
 * @problem.severity warning
 */

import java

from TryStmt t, BlockStmt f, ThrowStmt th
where
  f = t.getFinally() and
  th.getEnclosingStmt*() = t
select f, "Finally block executes when this try statement throws."
