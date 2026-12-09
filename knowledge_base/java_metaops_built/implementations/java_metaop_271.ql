/**
 * @id java/throw-expression
 * @kind problem
 * @problem.severity recommendation
 */
import java

from ThrowStmt t
select t.getExpr(), "Thrown expression"
