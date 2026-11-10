/**
 * @name python_metaop_159
 * @description Generated final CodeQL for MetaOp: 获取属性访问的对象
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_159
 */

import python

from Attribute attr
select attr, attr.getObject(), "Attribute receiver object."
