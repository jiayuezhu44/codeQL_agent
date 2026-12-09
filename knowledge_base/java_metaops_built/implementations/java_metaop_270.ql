/**
 * @name Get finally branch of try statement
 * @description Reports the finally block associated with each try statement.
 * @kind problem
 * @id java_metaop_270
 */

import java

from TryStmt t, BlockStmt finallyBlock
where finallyBlock = t.getFinally()
select finallyBlock, "Finally branch of this try statement."

