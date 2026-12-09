/**
 * @name Get type of thrown expression
 * @description Reports the resolved type of each thrown expression.
 * @kind problem
 * @id java_metaop_544
 */
import java

from ThrowStmt throwStmt, Expr thrown
where thrown = throwStmt.getExpr()
select thrown, "Thrown expression has type " + thrown.getType().toString()
