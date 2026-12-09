/**
 * @name If statement with an else branch
 * @description Finds if statements that have an else branch.
 * @kind problem
 * @id java_metaop_252
 */

import java

from IfStmt ifStmt, Stmt elseStmt
where elseStmt = ifStmt.getElse()
select ifStmt, "This if statement has an else branch."
