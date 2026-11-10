/**
 * @name python_metaop_123_args
 * @description Generated final CodeQL for MetaOp: 获取调用中的 *args 实参
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_123_args
 */

import python

from Call call, Expr arg
where arg = call.getStarArg() or arg = call.getStarargs()
select call, arg, "Call has a starred argument."
