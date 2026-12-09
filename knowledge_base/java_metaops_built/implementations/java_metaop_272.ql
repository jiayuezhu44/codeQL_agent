/**
 * @name Throwing IllegalArgumentException
 * @description Finds throw statements whose expression has static type java.lang.IllegalArgumentException.
 * @kind problem
 * @id java_metaop_272
 */

import java

from ThrowStmt stmt, RefType thrownType
where
  thrownType = stmt.getExpr().getType() and
  thrownType.hasQualifiedName("java.lang", "IllegalArgumentException")
select stmt, "Throwing an IllegalArgumentException."
