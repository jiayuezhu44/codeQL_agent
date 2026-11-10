/**
 * @name python_metaop_374_yield
 * @description Generated final CodeQL for MetaOp: 获取 yield 的值
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_374_yield
 */

import python

from Yield y, Expr e
where e = y.getASubExpression()
select y, e, "Yield expression value."
