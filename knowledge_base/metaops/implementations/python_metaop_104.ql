/**
 * @name python_metaop_104_cls
 * @description Generated final CodeQL for MetaOp: 检查参数名称是否为 cls
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_104_cls
 */

import python

from Parameter p
where p.getName() = "cls"
select p, "Parameter name is cls."
