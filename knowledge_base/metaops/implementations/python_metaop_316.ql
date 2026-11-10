/**
 * @name python_metaop_316
 * @description Generated final CodeQL for MetaOp: 获取函数返回值类型注解
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_316
 */

import python

from Function f, FunctionExpr fe, Expr ann
where fe = f.getDefinition() and ann = fe.getReturns()
select f, ann, "Function return type annotation."
