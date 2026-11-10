/**
 * @name python_metaop_114_vararg
 * @description Generated final CodeQL for MetaOp: 检查参数是否为 vararg 参数
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_114_vararg
 */

import python

from Parameter p
where p.isVarargs()
select p, "Parameter is varargs."
