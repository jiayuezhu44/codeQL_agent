/**
 * @name Get loop header CFG node
 * @description Identifies the condition expression of each while loop as its loop-head node.
 * @kind problem
 * @id java_metaop_405
 * @problem.severity warning
 */

import java

from WhileStmt loop
select loop.getCondition() as condition, "Loop header CFG node"

