/**
 * @name Get one catch clause of a try statement
 * @description Finds each catch clause belonging to a try statement.
 * @kind problem
 * @problem.severity warning
 * @id java/catch-clause-of-try
 */
import java

from CatchClause cc
select cc, "Catch clause belonging to a try statement"
