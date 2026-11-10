/**
 * @name python_metaop_359_await
 * @description Generated final CodeQL for MetaOp: 获取 await 表达式
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_359_await
 */

import python

from Await a
select a, "Await expression."
