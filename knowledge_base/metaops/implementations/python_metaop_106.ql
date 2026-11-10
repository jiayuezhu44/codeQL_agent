/**
 * @name python_metaop_106
 * @description Generated final CodeQL for MetaOp: 检查参数是否具有类型注解
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_106
 */

import python

from Parameter p
where exists(Expr ann | ann = p.getAnnotation())
select p, "Parameter has a type annotation."
