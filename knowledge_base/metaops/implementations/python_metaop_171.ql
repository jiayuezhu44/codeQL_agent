/**
 * @name python_metaop_171
 * @description Generated final CodeQL for MetaOp: 检查属性是否为实例属性
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_171
 */

import python

from Attribute attr
where attr.getObject().toString() = "self"
select attr, "Attribute is an instance attribute candidate."
