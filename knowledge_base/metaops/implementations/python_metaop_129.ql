/**
 * @name python_metaop_129
 * @description Generated final CodeQL for MetaOp: 获取变量定义
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_129
 */

import python

from Variable v, Name n
where n.defines(v)
select v, n, "Variable definition."
