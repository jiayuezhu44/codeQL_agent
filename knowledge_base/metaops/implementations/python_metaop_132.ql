/**
 * @name python_metaop_132
 * @description Generated final CodeQL for MetaOp: 获取变量所在作用域
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_132
 */

import python

from Variable v
select v, v.getScope(), "Variable scope."
