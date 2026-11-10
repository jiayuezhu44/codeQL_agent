/**
 * @name python_metaop_172
 * @description Generated final CodeQL for MetaOp: 检查属性是否为类属性
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_172
 */

import python

from Class c, Assign a, Name n
where a = c.getAStmt() and a.contains(n)
select c, n, "Class body assignment defines a class attribute candidate."
