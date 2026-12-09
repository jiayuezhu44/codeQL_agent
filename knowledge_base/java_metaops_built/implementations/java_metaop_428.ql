/**
 * @name Strict control-flow node dominance
 * @description Reports pairs where one source-level control-flow node strictly dominates another.
 * @kind problem
 * @id java_metaop_428
 */
import java

from Stmt a, Stmt b
where
  a != b and
  a.getControlFlowNode().dominates(b.getControlFlowNode()) and
  a.getEnclosingCallable() = b.getEnclosingCallable() and
  exists(Stmt predecessor | predecessor.getEnclosingCallable() = a.getEnclosingCallable() and predecessor != a and predecessor != b)
select b, "This statement is strictly dominated by another statement.", a, "Dominator"
