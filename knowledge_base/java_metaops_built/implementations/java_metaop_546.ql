/**
 * @name Catch parameter has IllegalArgumentException type
 * @description Finds catch parameters declared with java.lang.IllegalArgumentException.
 * @kind problem
 * @id java/catch-parameter-illegal-argument-exception
 * @problem.severity warning
 */
import java

from CatchClause c, LocalVariableDeclExpr parameter
where parameter = c.getVariable() and
  c.getACaughtType().hasQualifiedName("java.lang", "IllegalArgumentException")
select parameter, "Catch parameter has type IllegalArgumentException."
