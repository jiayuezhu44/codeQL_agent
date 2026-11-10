/**
 * @name python_metaop_054_iter
 * @description Generated final CodeQL for MetaOp: 检查类是否定义 __iter__ 方法
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_054_iter
 */

import python

from Class c, Function m
where m = c.getMethod("__iter__")
select c, m, "Class defines this method."
