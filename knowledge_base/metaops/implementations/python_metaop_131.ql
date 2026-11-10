/**
 * @name python_metaop_131
 * @description Generated final CodeQL for MetaOp: 获取变量的所有访问
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_131
 */

import python

from Variable v, Name n
where
  n = v.getALoad() and
  exists(v.getAStore()) // C1: exclude builtin-only variables with no program definition
select v, n, "Variable access/reference."
