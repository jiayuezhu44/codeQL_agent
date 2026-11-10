/**
 * @name python_metaop_084_return
 * @description Generated final CodeQL for MetaOp: 检查函数是否存在 return 语句
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_084_return
 */

import python

from Function f
where exists(Return r | f.contains(r))
select f, "Function contains a return statement."
