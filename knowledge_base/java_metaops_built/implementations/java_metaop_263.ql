/**
 * @name Get while statement condition
 * @description Gets the condition of each while statement.
 * @kind problem
 * @id java/while-condition
 * @problem.severity recommendation
 */

import java

from WhileStmt w
select w.getCondition(), "While statement condition"

