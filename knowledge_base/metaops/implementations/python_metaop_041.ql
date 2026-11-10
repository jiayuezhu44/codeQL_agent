/**
 * @name class_is_empty
 * @description Checks whether a class has no body statements except pass.
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/class-is-empty
 */

import python

from Class c
where not exists(Stmt s |
  s = c.getAStmt() and
  not s instanceof Pass
)
select c, "Class body is empty except for pass statements."
