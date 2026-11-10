/**
 * @name python_metaop_333_except
 * @description Generated final CodeQL for MetaOp: 获取 except 分支的异常变量名
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_333_except
 */

import python

from ExceptionHandler h, Expr name
where name = h.getName()
select h, name, "Exception handler variable name."
