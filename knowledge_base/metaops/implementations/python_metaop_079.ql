/**
 * @name python_metaop_079
 * @description Generated final CodeQL for MetaOp: 检查函数是否具有返回类型注解
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_079
 */

import python

from Function f
where exists(FunctionExpr fe, Expr returns | fe = f.getDefinition() and returns = fe.getReturns())
select f, "Function has a return annotation."
