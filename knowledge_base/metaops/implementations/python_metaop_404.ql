/**
 * @name python_metaop_404_with
 * @description Generated final CodeQL for MetaOp: 检查节点是否位于 with 语句中
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_404_with
 */

import python

from Stmt s, With w
where w.contains(s) and s != w
select s, w, "Node/statement is inside a with statement."
