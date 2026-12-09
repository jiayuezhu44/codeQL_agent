/**
 * @name Use may observe multiple definitions
 * @description Reports a variable read reachable from an SSA phi with multiple inputs.
 * @kind problem
 * @id java_metaop_454
 */
import java
import semmle.code.java.dataflow.SSA

from VarRead read, SsaPhiNode phi, SsaVariable d1, SsaVariable d2
where
  phi.getAFirstUse() = read and
  phi.getAnInput() = d1 and
  phi.getAnInput() = d2 and
  d1 != d2
select read, "This use may observe multiple definitions."

