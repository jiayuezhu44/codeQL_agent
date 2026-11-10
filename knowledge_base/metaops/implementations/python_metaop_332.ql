/**
 * @name python_metaop_332_except
 * @description Generated final CodeQL for MetaOp: 获取 except 分支捕获的异常类型
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_332_except
 */

import python

from ExceptionHandler h, Expr typ
where typ = h.getType()
select h, typ, "Exception handler caught type."
