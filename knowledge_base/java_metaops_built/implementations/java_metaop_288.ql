/**
 * @name False branch value equal to 2
 * @description Selects the false-branch expression when its value is the integer constant 2.
 * @kind problem
 * @problem.severity recommendation
 * @id java/false-branch-expression
 */
import java

from ConditionalExpr c, Expr e, IntegerLiteral lit
where
  e = c.getBranchExpr(false) and
  lit = e and
  lit.getValue() = "2"
select e, "False branch expression"
