/**
 * @name python_metaop_144
 * @description Generated final CodeQL for MetaOp: 检查变量是否被初始化
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_144
 */

import python

from Variable v, Name n
where n.defines(v)
select v, n, "Variable definition."
