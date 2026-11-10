/**
 * @name python_metaop_402
 * @description Generated final CodeQL for MetaOp: 检查节点是否位于条件分支中
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_402
 */

import python

from Stmt s, If i
where i.contains(s) and s != i
select s, i, "Node/statement is inside a conditional branch."
