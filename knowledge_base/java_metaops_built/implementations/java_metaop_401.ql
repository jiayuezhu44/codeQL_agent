/**
 * @name Get returned expression of return statement
 * @description Reports the expression returned by each return statement that has one.
 * @kind problem
 * @id java_metaop_401
 */

import java

from ReturnStmt ret, Expr expr
where expr = ret.getExpr()
select expr, "Returned expression."
