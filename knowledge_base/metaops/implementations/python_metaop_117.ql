/**
 * @name python_metaop_117_kwargs
 * @description Generated final CodeQL for MetaOp: 检查参数是否为 **kwargs
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_117_kwargs
 */

import python

from Parameter p
where p.isKwargs()
select p, "Parameter is kwargs."
