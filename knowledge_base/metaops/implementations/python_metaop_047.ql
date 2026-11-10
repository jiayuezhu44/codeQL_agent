/**
 * @name python_metaop_047_namedtuple
 * @description Generated final CodeQL for MetaOp: 检查类是否为 namedtuple 类
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_047_namedtuple
 */

import python

from Class c
where
  exists(Expr base | base = c.getABase() and base.toString().matches("%NamedTuple%"))
  or c.toString().matches("%namedtuple%")
select c, "Class appears to be a namedtuple class."
