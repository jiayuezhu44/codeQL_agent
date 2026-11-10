/**
 * @name python_metaop_133
 * @description Generated final CodeQL for MetaOp: 检查变量是否为局部变量
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_133
 */

import python

from LocalVariable v
select v, "Variable is local."
