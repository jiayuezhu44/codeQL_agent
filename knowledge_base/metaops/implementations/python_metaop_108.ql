/**
 * @name python_metaop_108
 * @description Generated final CodeQL for MetaOp: 检查参数是否具有默认值
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_108
 */

import python

from Parameter p
where exists(Expr d | d = p.getDefault())
select p, "Parameter has a default value."
