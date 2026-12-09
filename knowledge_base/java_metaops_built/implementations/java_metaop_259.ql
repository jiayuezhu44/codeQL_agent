/**
 * @name Switch rule RHS
 * @description Gets the right hand side of an arrow switch rule.
 * @kind problem
 * @id java/switch-rule-rhs
 * @problem.severity warning
 */
import java

from SwitchCase c, Expr e
where c.isRule() and e = c.getRuleExpression()
select e, "Arrow switch rule RHS"
