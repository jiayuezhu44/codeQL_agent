/**
 * @name python_metaop_282_int
 * @description Generated final CodeQL for MetaOp: 检查数字字面量是否为 int
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_282_int
 */

import python

from IntegerLiteral n
select n, n.getValue(), "Integer literal value."
