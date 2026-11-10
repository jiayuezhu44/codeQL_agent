/**
 * @name python_metaop_099
 * @description Generated final CodeQL for MetaOp: 获取参数所在函数
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_099
 */

import python

from Function f, Parameter p
where p = f.getAnArg()
select p, f, "Parameter belongs to this function."
