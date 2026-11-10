/**
 * @name python_metaop_314
 * @description Generated final CodeQL for MetaOp: 获取变量的类型注解
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_314
 */

import python

from AnnAssign a, Expr ann
where ann = a.getAnnotation()
select a, ann, "Variable type annotation."
