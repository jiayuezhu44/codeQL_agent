/**
 * @name python_metaop_241
 * @description Generated final CodeQL for MetaOp: 检查表达式是否为属性访问
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_241
 */

import python

from Expr e
where e instanceof Attribute
select e, "Expression is an attribute access."
