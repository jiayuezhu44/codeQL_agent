/**
 * @name Boolean expression operand
 * @description Gets each immediate operand of a boolean shortcut expression.
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_234
 */
import python

from BoolExpr b, Expr e
where e = b.getASubExpression()
select b, e, "Boolean expression operand."
