/**
 * @name python_metaop_109
 * @description Generated final CodeQL for MetaOp: 获取参数默认值
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_109
 */

import python

from Parameter p, Expr d
where d = p.getDefault()
select p, d, "Parameter default value."
