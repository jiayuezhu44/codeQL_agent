/**
 * @name class_has_docstring
 * @description Checks whether a class body contains a string-literal expression statement.
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/class-has-docstring
 */

import python

from Class c
where exists(ExprStmt s, StringLiteral doc |
  s = c.getAStmt() and
  s.getValue() = doc
)
select c, "Class has a docstring candidate."
