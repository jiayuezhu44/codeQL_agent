/**
 * @name python_metaop_291_set
 * @description Generated final CodeQL for MetaOp: 获取 set 字面量的一个元素
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_291_set
 */

import python

from Set s, Expr e
where e = s.getASubExpression()
select s, e, "Set element."
