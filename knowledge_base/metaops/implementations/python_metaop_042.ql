/**
 * @name class_is_nested_class
 * @description Checks whether a class is syntactically contained in another class.
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/class-is-nested
 */

import python

from Class inner, Class outer
where
  outer.contains(inner) and
  outer != inner
select inner, outer, "Class is nested in another class."
