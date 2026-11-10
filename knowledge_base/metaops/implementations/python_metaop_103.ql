/**
 * @name python_metaop_103_self
 * @description Generated final CodeQL for MetaOp: 检查参数名称是否为 self
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_103_self
 */

import python

from Parameter p
where p.getName() = "self"
select p, "Parameter name is self."
