/**
 * @name python_metaop_124_kwargs
 * @description Generated final CodeQL for MetaOp: 获取调用中的 **kwargs 实参
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_124_kwargs
 */

import python

from Call call, Expr kwargs
where kwargs = call.getKwargs()
select call, kwargs, "Call has a kwargs argument."
