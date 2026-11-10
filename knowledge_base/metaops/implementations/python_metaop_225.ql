/**
 * @name python_metaop_225
 * @description Generated final CodeQL for MetaOp: 获取二元表达式操作符
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_225
 */

import python

from BinaryExpr b
select b, b.getOp().toString(), "Binary expression operator."
