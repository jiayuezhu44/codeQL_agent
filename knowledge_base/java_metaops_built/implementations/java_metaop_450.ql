/**
 * @name Reads sharing an SSA definition
 * @description Finds two variable reads that share the same SSA definition.
 * @kind problem
 * @id java/reads-sharing-ssa-definition
 * @problem.severity warning
 */
import java
import semmle.code.java.dataflow.SSA

from VarRead r1, VarRead r2, SsaDefinition d
where
  r1 != r2 and
  r1.getEnclosingCallable() = r2.getEnclosingCallable() and
  d.getARead() = r1 and
  d.getARead() = r2
select r1, "This read shares an SSA definition with another read.", r2, "The other read shares this SSA definition."
