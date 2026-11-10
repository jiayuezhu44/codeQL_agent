/**
 * @name python_metaop_140
 * @description Generated final CodeQL for MetaOp: 检查变量访问是否为读取
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_140
 */

import python

from Variable v, Name n
where n.uses(v)
select v, n, "Variable access/reference."
