/**
 * @name python_metaop_228
 * @description Generated final CodeQL for MetaOp: 获取一元表达式操作符
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_228
 */

import python

from UnaryExpr u
select u, u.getOp().toString(), "Unary expression operator."
