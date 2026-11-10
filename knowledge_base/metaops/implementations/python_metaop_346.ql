/**
 * @name python_metaop_346_except
 * @description Generated final CodeQL for MetaOp: 检查语句是否位于 except 块中
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_346_except
 */

import python

from Stmt s, ExceptionHandler h
where h.contains(s) and s != h
select s, h, "Statement is inside an except block."
