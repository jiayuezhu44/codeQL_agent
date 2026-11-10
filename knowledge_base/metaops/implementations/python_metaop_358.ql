/**
 * @name python_metaop_358_async
 * @description Generated final CodeQL for MetaOp: 检查函数是否为 async 函数
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_358_async
 */

import python

from Function f
where f.isAsync()
select f, "Function is async."
