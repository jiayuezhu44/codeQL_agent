/**
 * @name Finally block executes on normal path
 * @description Reports finally blocks associated with try statements, which execute when the try completes normally.
 * @kind problem
 * @id java_metaop_553
 */

import java

from TryStmt tryStmt, BlockStmt finallyBlock
where finallyBlock = tryStmt.getFinally()
select finallyBlock, "This finally block executes when the try statement completes normally."
