/**
 * @name python_metaop_069_coroutine_function
 * @description Generated final CodeQL for MetaOp: 检查函数是否为 coroutine function
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_069_coroutine_function
 */

import python

from Function f
where f.isAsync()
select f, "Function is async."
