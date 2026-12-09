/**
 * @name Finally block on an exceptional path
 * @description Reports a finally block when its try body contains an explicit throw.
 * @kind problem
 * @id java_metaop_552
 */
import java

from TryStmt t, ThrowStmt th, BlockStmt fin
where
  fin = t.getFinally() and
  th.getEnclosingStmt*() = t
select fin, "This finally block is associated with a try body containing an explicit throw."

