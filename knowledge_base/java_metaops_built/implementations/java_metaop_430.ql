/**
 * @id java_metaop_430
 * @kind problem
 * @problem.severity warning
 */
import java

from ControlFlowNode a, ControlFlowNode b, LocalVariableDeclExpr aDecl, LocalVariableDeclExpr bDecl
where
  a = aDecl.getControlFlowNode() and
  b = bDecl.getControlFlowNode() and
  a.getEnclosingCallable() = b.getEnclosingCallable() and
  b.strictlyPostDominates(a) and
  a != b
select a, "This control-flow node is strictly post-dominated by another node."
