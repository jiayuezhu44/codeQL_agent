/**
 * @name python_metaop_158
 * @description Generated final CodeQL for MetaOp: 获取属性名称
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_158
 */

import python

from Attribute attr
select attr, attr.getName(), "Attribute name."
