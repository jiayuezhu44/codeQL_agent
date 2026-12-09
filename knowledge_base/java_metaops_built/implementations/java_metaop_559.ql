/**
 * @id java_metaop_559
 * @kind problem
 * @problem.severity warning
 */
import java

from SynchronizedStmt stmt
select stmt.getExpr(), "Lock expression of synchronized statement"
