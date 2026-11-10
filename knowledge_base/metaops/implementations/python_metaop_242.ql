/**
 * @name python_metaop_242
 * @description Generated final CodeQL for MetaOp: 检查表达式是否为下标访问
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_242
 */

import python

from Expr e
where e instanceof Subscript
select e, "Expression is a subscript access."
