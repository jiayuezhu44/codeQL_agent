/**
 * @name Get a catch branch of a try statement
 * @description Identifies each catch clause and its owning try statement.
 * @kind problem
 * @id java/metaop269
 * @problem.severity warning
 */

import java

from CatchClause catchClause, TryStmt tryStmt
where tryStmt = catchClause.getTry()
select catchClause, "Catch clause belongs to this try statement: " + tryStmt.toString()

