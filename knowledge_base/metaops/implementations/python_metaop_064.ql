/**
 * @name python_metaop_064
 * @description Generated final CodeQL for MetaOp: 检查方法是否为实例方法
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_064
 */

import python

from Function f
where f.isMethod() and f.getArgName(0) = "self"
select f, "Function is an instance method candidate."
