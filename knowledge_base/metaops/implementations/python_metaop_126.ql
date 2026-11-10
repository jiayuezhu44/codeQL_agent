/**
 * @name python_metaop_126_none
 * @description Generated final CodeQL for MetaOp: 检查实参是否为 None
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_126_none
 */

import python

from Call call, Expr arg
where arg = call.getAnArg() and arg instanceof None
select call, arg, "Call argument is None."
