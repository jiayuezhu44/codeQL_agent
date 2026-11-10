/**
 * @name python_metaop_224
 * @description Generated final CodeQL for MetaOp: 获取二元表达式右操作数
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_224
 */

import python

from BinaryExpr b
select b, b.getRight(), "Binary expression right operand."
