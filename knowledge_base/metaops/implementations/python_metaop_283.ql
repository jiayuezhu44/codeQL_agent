/**
 * @name python_metaop_283_float
 * @description Generated final CodeQL for MetaOp: 检查数字字面量是否为 float
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_283_float
 */

import python

from FloatLiteral n
select n, n.getValue(), "Float literal value."
