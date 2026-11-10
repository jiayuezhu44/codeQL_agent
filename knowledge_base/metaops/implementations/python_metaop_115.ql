/**
 * @name python_metaop_115_args
 * @description Generated final CodeQL for MetaOp: 检查参数是否为 *args
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_115_args
 */

import python

from Parameter p
where p.isVarargs()
select p, "Parameter is varargs."
