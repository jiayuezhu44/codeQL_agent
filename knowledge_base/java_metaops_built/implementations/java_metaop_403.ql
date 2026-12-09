/**
 * @name Statement inside a loop body
 * @description Checks whether a statement is located within the body of a loop.
 * @kind problem
 * @id java_metaop_403
 */

import java

from Stmt stmt, Stmt loop
where
  (
    loop instanceof WhileStmt and
    loop.(WhileStmt).getBody().getAChild*() = stmt
    or loop instanceof DoStmt and
    loop.(DoStmt).getBody().getAChild*() = stmt
    or loop instanceof ForStmt and
    loop.(ForStmt).getBody().getAChild*() = stmt
    or loop instanceof EnhancedForStmt and
    loop.(EnhancedForStmt).getBody().getAChild*() = stmt
  )
select stmt, "This statement is inside a loop body."
