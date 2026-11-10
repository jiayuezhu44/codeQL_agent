/**
 * @name python_metaop_169_none
 * @description Generated final CodeQL for MetaOp: 检查属性是否被赋值为 None
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_169_none
 */

import python

from Assign a, Attribute attr, Expr value
where a.contains(attr) and value = a.getValue() and value instanceof None
select attr, value, "Attribute is assigned None."
