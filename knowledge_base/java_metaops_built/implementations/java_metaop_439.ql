/**
 * @id java_metaop_439
 * @kind problem
 * @problem.severity recommendation
 */
import java
import semmle.code.java.dataflow.SSA

from SsaSourceVariable source, SsaDefinition def, Expr read
where
  def = source.getAnSsaVariable() and
  read = def.getARead()
select read, "SSA variable read."
