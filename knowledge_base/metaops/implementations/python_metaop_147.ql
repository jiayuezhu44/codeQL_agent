/**
 * @name python_metaop_147
 * @description Generated final CodeQL for MetaOp: 检查变量是否具有类型注解
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_147
 */

import python

from AnnAssign a, Expr ann
where ann = a.getAnnotation()
select a, ann, "Variable annotation."
