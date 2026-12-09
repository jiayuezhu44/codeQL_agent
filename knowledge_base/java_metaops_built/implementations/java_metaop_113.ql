/**
 * @name Return statements with expressions
 * @description Finds return statements that return a value.
 * @kind problem
 * @id java_metaop_113
 */

import java

from ReturnStmt stmt, Expr expr
where expr = stmt.getExpr()
select stmt, "Return statement with an expression."
