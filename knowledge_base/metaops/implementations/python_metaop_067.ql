/**
 * @name python_metaop_067_async_function
 * @description Generated final CodeQL for MetaOp: 检查函数是否为 async function
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_067_async_function
 */

import python

from Function f
where f.isAsync()
select f, "Function is async."
