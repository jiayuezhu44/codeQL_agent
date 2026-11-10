/**
 * @name python_metaop_078
 * @description Generated final CodeQL for MetaOp: 获取函数的返回类型注解
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_078
 */

import python

from Function f, FunctionExpr fe, Expr returns
where fe = f.getDefinition() and returns = fe.getReturns()
select f, returns, "Function return annotation."
