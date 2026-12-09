/**
 * @kind problem
 * @id java-metaop-273
 * @severity warning
 */
import java

from ThrowStmt stmt
where
  stmt.getExpr().getType() instanceof RefType and
  stmt.getExpr().getType().(RefType).hasQualifiedName("java.lang", "IllegalArgumentException")
select stmt, "This throw statement throws an IllegalArgumentException."

