/**
 * @name python_metaop_051_exit
 * @description Generated final CodeQL for MetaOp: 检查类是否定义 __exit__ 方法
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_051_exit
 */

import python

from Class c, Function m
where m = c.getMethod("__exit__")
select c, m, "Class defines this method."
