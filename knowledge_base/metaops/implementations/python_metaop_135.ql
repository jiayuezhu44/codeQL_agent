/**
 * @name python_metaop_135_nonlocal
 * @description Generated final CodeQL for MetaOp: 检查变量是否为 nonlocal 变量
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_135_nonlocal
 */

import python

from NonLocalVariable v
select v, "Variable is nonlocal."
