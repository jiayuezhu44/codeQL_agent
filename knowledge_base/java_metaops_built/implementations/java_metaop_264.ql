/**
 * @name Get condition of do-while statement
 * @description Identifies the condition expression of each do-while statement.
 * @kind problem
 * @id java/metaop/264
 * @problem.severity recommendation
 */
import java

from DoStmt stmt
select stmt.getCondition(), "Condition of this do-while statement"
