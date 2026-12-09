/**
 * @name Get finally block
 * @description Identifies the finally block associated with a try statement.
 * @kind problem
 * @id java_metaop_548
 */

import java

from TryStmt t, BlockStmt finallyBlock
where finallyBlock = t.getFinally()
select finallyBlock, "Finally block"
