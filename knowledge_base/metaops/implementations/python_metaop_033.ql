/**
 * @name class_has_specified_decorator
 * @description Checks whether a class has a decorator with the specified simple name.
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/class-has-specified-decorator
 */

import python

from Class c, Expr decorator
where
  decorator = c.getADecorator() and
  decorator instanceof Name and
  decorator.(Name).getId() = "deco"
select c, decorator, "Class has the specified decorator."
