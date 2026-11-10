/**
 * @name class_specifies_metaclass
 * @description Checks whether a class specifies a metaclass expression.
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/class-specifies-metaclass
 */

import python

from Class c
where exists(Expr meta | meta = c.getMetaClass())
select c, "Class specifies a metaclass."
