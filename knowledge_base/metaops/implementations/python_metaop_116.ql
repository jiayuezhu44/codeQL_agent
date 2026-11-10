/**
 * @name python_metaop_116_kwarg
 * @description Generated final CodeQL for MetaOp: 检查参数是否为 kwarg 参数
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_116_kwarg
 */

import python

from Parameter p
where p.isKwargs()
select p, "Parameter is kwargs."
