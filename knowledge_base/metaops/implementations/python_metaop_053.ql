/**
 * @name python_metaop_053_aexit
 * @description Generated final CodeQL for MetaOp: 检查类是否定义 __aexit__ 方法
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_053_aexit
 */

import python

from Class c, Function m
where m = c.getMethod("__aexit__")
select c, m, "Class defines this method."
