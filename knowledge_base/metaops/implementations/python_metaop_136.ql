/**
 * @name python_metaop_136
 * @description Generated final CodeQL for MetaOp: 检查变量是否为函数参数
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_136
 */

import python

from Variable v
where v.isParameter()
select v, "Variable is a function parameter."
