/**
 * @id java/synchronized-lock-expression
 * @kind problem
 * @problem.severity warning
 */
import java

from SynchronizedStmt sync
select sync.getExpr(), "Lock expression of synchronized statement"
