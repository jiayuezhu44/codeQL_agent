/**
 * @name python_metaop_070
 * @description Generated final CodeQL for MetaOp: 检查函数是否为嵌套函数
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_070
 */

import python

from Function inner, Function outer
where outer.contains(inner) and outer != inner
select inner, outer, "Function is nested in this outer function."
