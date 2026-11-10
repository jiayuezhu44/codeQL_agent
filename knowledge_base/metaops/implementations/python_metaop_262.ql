/**
 * @name python_metaop_262
 * @description Generated final CodeQL for MetaOp: 检查语句是否位于循环中
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_262
 */

import python

from Stmt s, Stmt loop
where (loop instanceof For or loop instanceof While) and loop.contains(s) and s != loop
select s, loop, "Statement is inside a loop."
