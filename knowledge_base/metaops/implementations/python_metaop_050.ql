/**
 * @name python_metaop_050_enter
 * @description Generated final CodeQL for MetaOp: 检查类是否定义 __enter__ 方法
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_050_enter
 */

import python

from Class c, Function m
where m = c.getMethod("__enter__")
select c, m, "Class defines this method."
