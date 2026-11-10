/**
 * @name python_metaop_102
 * @description Generated final CodeQL for MetaOp: 检查参数是否为第一个参数
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_102
 */

import python

from Parameter p, Return r, Name n
where
  p.getPosition() = 0 and
  r.getValue() = n and
  n.uses(p.getVariable())
select p, "Parameter is the first parameter."
