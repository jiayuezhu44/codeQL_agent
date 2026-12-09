/**
 * @name Catch parameter declared as IllegalArgumentException
 * @description Finds catch parameters whose declared type is exactly java.lang.IllegalArgumentException.
 * @kind problem
 * @id java_metaop_268
 */

import java

from CatchClause c
where
  c.getACaughtType().hasQualifiedName("java.lang", "IllegalArgumentException")
select c, "Catch parameter is declared as java.lang.IllegalArgumentException."
