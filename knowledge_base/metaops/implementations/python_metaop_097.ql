/**
 * @name python_metaop_097
 * @description Generated final CodeQL for MetaOp: 获取函数的控制流入口
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_097
 */

import python

from Function f
select f, f.getScope().getEntryNode(), "Function control-flow entry node."
