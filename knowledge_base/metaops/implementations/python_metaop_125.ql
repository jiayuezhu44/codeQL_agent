/**
 * @name python_metaop_125
 * @description Generated final CodeQL for MetaOp: 检查实参是否为字面量
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_125
 */

import python

from Call call, Expr arg
where arg = call.getAnArg() and arg.isConstant()
select call, arg, "Call argument is a literal/constant expression."
