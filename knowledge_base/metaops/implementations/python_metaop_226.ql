/**
 * @name python_metaop_226_x
 * @description Generated final CodeQL for MetaOp: 检查二元表达式操作符是否为指定的 x
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_226_x
 */

import python

from BinaryExpr b where b.getOp().toString() = "Add"
select b, b.getOp().toString(), "Binary expression operator."
