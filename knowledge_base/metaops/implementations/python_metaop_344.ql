/**
 * @name python_metaop_344_raise
 * @description Generated final CodeQL for MetaOp: 检查 raise 语句是否重新抛出异常
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_344_raise
 */

import python

from Raise r
where not exists(Expr e | e = r.getRaised())
select r, "Bare raise rethrows the current exception."
