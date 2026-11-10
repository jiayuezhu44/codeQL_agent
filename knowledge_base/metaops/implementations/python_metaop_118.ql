/**
 * @name python_metaop_118
 * @description Generated final CodeQL for MetaOp: 获取函数调用的一个实参
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_118
 */

import python

from Call call, Expr arg
where arg = call.getAnArg()
select call, arg, "Call has this argument."
