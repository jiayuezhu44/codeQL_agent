/**
 * @name python_metaop_055_next
 * @description Generated final CodeQL for MetaOp: 检查类是否定义 __next__ 方法
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_055_next
 */

import python

from Class c, Function m
where m = c.getMethod("__next__")
select c, m, "Class defines this method."
