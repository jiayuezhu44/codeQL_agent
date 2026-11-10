/**
 * @name class_base_expression
 * @description Gets a base expression of a Python class.
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/class-base-expression
 */

import python

from Class c, Expr base
where base = c.getABase()
select c, base, "Class has this base expression."
