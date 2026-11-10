/**
 * @name python_metaop_045_baseexception
 * @description Generated final CodeQL for MetaOp: 检查类是否继承自 BaseException
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_045_baseexception
 */

import python

from Class c, Expr base
where
  base = c.getABase() and
  (base.toString() = "BaseException" or base.toString().matches("%.BaseException"))
select c, base, "Class inherits from BaseException."
