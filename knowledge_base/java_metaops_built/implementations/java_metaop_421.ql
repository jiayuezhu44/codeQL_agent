/**
 * @name Basic block dominance
 * @description Reports when a local-variable block is immediately dominated by another local-variable block.
 * @kind problem
 * @problem.severity warning
 * @id java/java_metaop_421
 */

import java

from BasicBlock a, BasicBlock d, LocalVariableDeclStmt da, LocalVariableDeclStmt dd
where
  a != d and
  a.getEnclosingCallable() = d.getEnclosingCallable() and
  a.dominates(d) and
  da.getBasicBlock() = a and
  dd.getBasicBlock() = d and
  not exists(BasicBlock b |
    b != a and b != d and
    b.getEnclosingCallable() = d.getEnclosingCallable() and
    a.dominates(b) and b.dominates(d)
  )
select dd, "This local-variable block is immediately dominated by another local-variable block."

