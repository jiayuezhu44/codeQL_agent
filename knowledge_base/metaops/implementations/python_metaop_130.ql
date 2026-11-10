/**
 * @name python_metaop_130
 * @description Generated final CodeQL for MetaOp: 获取变量的一次访问
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_130
 */

import python

from Variable v, Name n
where n.uses(v)
select v, n, "Variable access/reference."
