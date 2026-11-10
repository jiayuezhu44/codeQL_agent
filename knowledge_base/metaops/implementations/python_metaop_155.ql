/**
 * @name python_metaop_155
 * @description Generated final CodeQL for MetaOp: 检查变量是否为未使用变量
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_155
 */

import python

from Variable v
where exists(Name n | n.defines(v)) and not exists(Name use | use.uses(v))
select v, "Variable is defined but not used."
