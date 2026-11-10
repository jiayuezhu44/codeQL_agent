/**
 * @name python_metaop_043
 * @description Generated final CodeQL for MetaOp: 获取类所在的外层类
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_043
 */

import python

from Class inner, Class outer
where outer.contains(inner) and outer != inner
select inner, outer, "Class is nested in this outer class."
