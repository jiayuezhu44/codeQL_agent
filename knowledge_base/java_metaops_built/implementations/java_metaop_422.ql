/**
 * @name Basic block strict dominance
 * @description Reports a basic block containing a local-variable declaration that is strictly dominated by another such basic block in the same callable.
 * @kind problem
 * @id java/metaop-422
 * @problem.severity warning
 */

import semmle.code.java.controlflow.Dominance

from BasicBlock a, BasicBlock b, ControlFlowNode an, ControlFlowNode bn,
     LocalVariableDeclStmt aDeclaration, LocalVariableDeclStmt bDeclaration
where
  a.getEnclosingCallable() = b.getEnclosingCallable() and
  a.strictlyDominates(b) and
  an.getBasicBlock() = a and
  an.injects(aDeclaration) and
  bn.getBasicBlock() = b and
  bn.injects(bDeclaration)
select b.getLocation(),
  "This basic block is strictly dominated by another basic block: " + a.toString()
