/**
 * @name python_metaop_335_except_except
 * @description Generated final CodeQL for MetaOp: 检查 except 是否为裸 except
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_335_except_except
 */

import python

from ExceptionHandler h
where not exists(Expr typ | typ = h.getType())
select h, "Bare except handler."
