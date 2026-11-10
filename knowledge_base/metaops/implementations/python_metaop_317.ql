/**
 * @name python_metaop_317
 * @description Generated final CodeQL for MetaOp: 检查类型注解是否存在
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_317
 */

import python

from Expr ann
where exists(Parameter p | ann = p.getAnnotation()) or exists(AnnAssign a | ann = a.getAnnotation()) or exists(Function f, FunctionExpr fe | fe = f.getDefinition() and ann = fe.getReturns())
select ann, "Type annotation exists."
