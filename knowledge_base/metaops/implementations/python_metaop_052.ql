/**
 * @name python_metaop_052_aenter
 * @description Generated final CodeQL for MetaOp: 检查类是否定义 __aenter__ 方法
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_052_aenter
 */

import python

from Class c, Function m
where m = c.getMethod("__aenter__")
select c, m, "Class defines this method."
