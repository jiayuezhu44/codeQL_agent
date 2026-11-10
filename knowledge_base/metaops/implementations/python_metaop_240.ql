/**
 * @name python_metaop_240
 * @description Generated final CodeQL for MetaOp: 检查表达式是否为函数调用
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_240
 */

import python

from Expr e
where e instanceof Call
select e, "Expression is a function call."
