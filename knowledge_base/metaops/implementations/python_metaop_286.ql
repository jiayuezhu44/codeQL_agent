/**
 * @name python_metaop_286_true
 * @description Generated final CodeQL for MetaOp: 检查字面量是否为 True
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_286_true
 */

import python

from BooleanLiteral b
where b.booleanValue() = true
select b, b.booleanValue(), "Boolean literal value."
