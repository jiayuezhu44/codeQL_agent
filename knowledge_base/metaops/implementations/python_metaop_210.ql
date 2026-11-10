/**
 * @name python_metaop_210
 * @description Generated final CodeQL for MetaOp: 检查调用结果是否被使用
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_210
 */

import python

from Call call
where not exists(ExprStmt s | s.getValue() = call)
select call, "Call result is used by a surrounding expression/statement."
