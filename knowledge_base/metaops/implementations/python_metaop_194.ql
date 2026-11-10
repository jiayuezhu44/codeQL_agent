/**
 * @name python_metaop_194
 * @description Generated final CodeQL for MetaOp: 获取调用的一个实参
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_194
 */

import python

from Call call, Expr arg
where arg = call.getAnArg()
select call, arg, "Call argument."
