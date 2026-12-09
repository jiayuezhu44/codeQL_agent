/**
 * @name Synchronization on this
 * @description Identifies synchronized blocks that use this as their monitor.
 * @kind problem
 * @problem.severity warning
 * @id java/synchronization-on-this
 */
import java

from SynchronizedStmt stmt, ThisAccess access
where stmt.getExpr() = access
select stmt, "This synchronized block uses the instance as its lock."
