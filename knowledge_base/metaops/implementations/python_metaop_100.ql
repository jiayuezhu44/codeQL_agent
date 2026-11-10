/**
 * @name python_metaop_100
 * @description Generated final CodeQL for MetaOp: 获取参数位置
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_100
 */

import python

from Parameter p, Return r, Name n
where
  r.getValue() = n and
  n.uses(p.getVariable())
select p, p.getPosition(), "Parameter position."
