/**
 * @name Catch parameter declared as IllegalArgumentException
 * @description Finds catch parameters whose declared type is exactly java.lang.IllegalArgumentException.
 * @kind problem
 * @problem.severity warning
 * @id java/metaop-267
 */

import java

from CatchClause c, LocalVariableDeclExpr e, RefType t
where
  e = c.getVariable() and
  t = e.getType() and
  t.hasQualifiedName("java.lang", "IllegalArgumentException")
select e, "Catch parameter is declared as java.lang.IllegalArgumentException."

