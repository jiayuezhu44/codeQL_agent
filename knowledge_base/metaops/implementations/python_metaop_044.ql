/**
 * @name python_metaop_044_exception
 * @description Generated final CodeQL for MetaOp: 检查类是否继承自 Exception
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_044_exception
 */

import python

from Class c, Expr base
where
  base = c.getABase() and
  (base.toString() = "Exception" or base.toString().matches("%.Exception"))
select c, base, "Class inherits from Exception."
