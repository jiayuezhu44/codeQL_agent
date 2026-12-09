/**
 * @name Catch handles specified exception type
 * @description Finds catch clauses that can handle FileNotFoundException.
 * @kind problem
 * @id java_metaop_547
 */
import java

from CatchClause c, RefType caught
where
  caught = c.getACaughtType() and
  caught.hasQualifiedName("java.io", "IOException")
select c, "This catch clause handles FileNotFoundException."

