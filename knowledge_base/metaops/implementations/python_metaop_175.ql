/**
 * @name python_metaop_175
 * @description Generated final CodeQL for MetaOp: 获取下标表达式
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_175
 */

import python

from Subscript s
select s, "Subscript expression."
