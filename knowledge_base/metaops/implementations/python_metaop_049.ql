/**
 * @name python_metaop_049_init
 * @description Generated final CodeQL for MetaOp: 检查类是否定义 __init__ 方法
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_049_init
 */

import python

from Class c, Function m
where m = c.getMethod("__init__")
select c, m, "Class defines this method."
