/**
 * @name If statement with else branch
 * @description Finds if statements that have an else branch.
 * @kind problem
 * @id java_metaop_253
 */
import java

from IfStmt stmt
where exists(stmt.getElse())
select stmt, "This if statement has an else branch."
