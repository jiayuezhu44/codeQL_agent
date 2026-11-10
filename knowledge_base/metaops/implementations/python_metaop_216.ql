/**
 * @name python_metaop_216
 * @description Generated final CodeQL for MetaOp: 获取赋值语句左侧表达式
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_216
 */

import python

from Assign a, Expr lhs
where lhs = a.getTarget(0)
select a, lhs, "Assignment left-hand side."
