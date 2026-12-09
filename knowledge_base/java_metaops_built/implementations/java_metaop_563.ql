/**
 * @name Synchronization on a class object
 * @description Identifies synchronized statements using a class literal as the lock.
 * @kind problem
 * @id java_metaop_563
 */
import java

from SynchronizedStmt stmt, TypeLiteral literal
where stmt.getExpr() = literal
select stmt, "Synchronization uses a class object as its lock."
