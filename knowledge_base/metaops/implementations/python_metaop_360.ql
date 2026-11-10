/**
 * @name python_metaop_360_await
 * @description Generated final CodeQL for MetaOp: 获取 await 的操作数表达式
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_360_await
 */

import python

from Await a, Expr e
where e = a.getASubExpression()
select a, e, "Await operand expression."
