/**
 * @name python_metaop_342_raise
 * @description Generated final CodeQL for MetaOp: 获取 raise 语句的异常表达式
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_342_raise
 */

import python

from Raise r, Expr e
where e = r.getRaised()
select r, e, "Raised exception expression."
