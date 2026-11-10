/**
 * @name python_metaop_287_false
 * @description Generated final CodeQL for MetaOp: 检查字面量是否为 False
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_287_false
 */

import python

from BooleanLiteral b
where b.booleanValue() = false
select b, b.booleanValue(), "Boolean literal value."
