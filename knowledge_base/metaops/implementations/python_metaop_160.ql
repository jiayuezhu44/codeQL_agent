/**
 * @name python_metaop_160
 * @description Generated final CodeQL for MetaOp: 获取属性访问表达式
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_160
 */

import python

from Attribute attr
select attr, "Attribute access expression."
