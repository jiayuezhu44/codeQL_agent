/**
 * @name python_metaop_285
 * @description Generated final CodeQL for MetaOp: 获取布尔字面量的值
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_285
 */

import python

from BooleanLiteral b
select b, b.booleanValue(), "Boolean literal value."
