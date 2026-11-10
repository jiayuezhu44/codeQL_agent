/**
 * @name python_metaop_227
 * @description Generated final CodeQL for MetaOp: 获取一元表达式操作数
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_227
 */

import python

from UnaryExpr u, Expr e
where e = u.getASubExpression()
select u, e, "Unary expression operand."
