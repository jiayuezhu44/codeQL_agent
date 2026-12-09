/**
 * @name Assignment creates a new variable version
 * @description Reports assignments that define a new value for a variable.
 * @kind problem
 * @id java_metaop_451
 */
import java

from AssignExpr assignment
select assignment, "This assignment creates a new variable version."
