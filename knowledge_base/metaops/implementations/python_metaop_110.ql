/**
 * @name python_metaop_110_none
 * @description Generated final CodeQL for MetaOp: 检查参数默认值是否为 None
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_110_none
 */

import python

from Parameter p, Expr d
where d = p.getDefault() and d instanceof None
select p, d, "Parameter default is None."
