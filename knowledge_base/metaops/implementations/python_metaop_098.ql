/**
 * @name python_metaop_098
 * @description Generated final CodeQL for MetaOp: 获取参数名称
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_098
 */

import python

from Parameter p
select p, p.getName(), "Parameter name."
