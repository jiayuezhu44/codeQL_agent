/**
 * @name python_metaop_105
 * @description Generated final CodeQL for MetaOp: 获取参数类型注解
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_105
 */

import python

from Parameter p, Expr ann
where ann = p.getAnnotation()
select p, ann, "Parameter type annotation."
