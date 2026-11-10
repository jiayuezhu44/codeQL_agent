/**
 * @name python_metaop_080_x
 * @description Generated final CodeQL for MetaOp: 检查函数返回类型注解是否为指定的 x 类型
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_080_x
 */

import python

from Function f, FunctionExpr fe, Expr returns
where fe = f.getDefinition() and returns = fe.getReturns() and returns.toString() = "int"
select f, returns, "Function return annotation."
