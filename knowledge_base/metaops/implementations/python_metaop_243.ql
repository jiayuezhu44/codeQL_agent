/**
 * @name python_metaop_243
 * @description Generated final CodeQL for MetaOp: 检查表达式是否为字面量
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_243
 */

import python

from Expr e
where e.isConstant()
select e, "Expression is a literal/constant."
