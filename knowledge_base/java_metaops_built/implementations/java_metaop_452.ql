/**
 * @name SSA merge use
 * @description Finds a variable use supplied by an SSA merge definition.
 * @kind problem
 * @id java/ssa-merge-use
 * @problem.severity warning
 */
import java
import semmle.code.java.dataflow.SSA

from VarRead read, SsaPhiNode phi
where
  phi.getAUse() = read
select read, "This use is supplied by an SSA merge definition."
