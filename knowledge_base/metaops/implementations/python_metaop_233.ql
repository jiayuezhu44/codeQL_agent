/**
 * @name python_metaop_233
 * @description Generated final CodeQL for MetaOp: 获取布尔表达式的操作符
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_233
 */

import python

from BoolExpr b
select b, b.getOperator(), "Boolean expression operator."
