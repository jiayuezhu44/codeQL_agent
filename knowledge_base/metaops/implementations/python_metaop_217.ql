/**
 * @name python_metaop_217
 * @description Generated final CodeQL for MetaOp: 获取赋值语句右侧表达式
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_217
 */

import python

from Assign a, Expr rhs
where rhs = a.getValue()
select a, rhs, "Assignment right-hand side."
