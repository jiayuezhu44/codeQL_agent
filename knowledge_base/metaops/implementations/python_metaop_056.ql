/**
 * @name python_metaop_056_call
 * @description Generated final CodeQL for MetaOp: 检查类是否定义 __call__ 方法
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_056_call
 */

import python

from Class c, Function m
where m = c.getMethod("__call__")
select c, m, "Class defines this method."
