/**
 * @name python_metaop_281
 * @description Generated final CodeQL for MetaOp: 获取数字字面量的值
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_281
 */

import python

from IntegerLiteral n
select n, n.getValue(), "Integer literal value."
