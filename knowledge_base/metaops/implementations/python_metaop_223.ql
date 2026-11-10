/**
 * @name python_metaop_223
 * @description Generated final CodeQL for MetaOp: 获取二元表达式左操作数
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_223
 */

import python

from BinaryExpr b
select b, b.getLeft(), "Binary expression left operand."
