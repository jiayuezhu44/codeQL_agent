/**
 * @name class_docstring_literal
 * @description Gets string-literal expression statements in a class body as docstring candidates.
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/class-docstring-literal
 */

import python

from Class c, ExprStmt s, StringLiteral doc
where
  s = c.getAStmt() and
  s.getValue() = doc
select c, doc, "Class docstring candidate: " + doc.getText()
