/**
 * @name Strict post-dominance
 * @description Reports when the block containing end strictly post-dominates the branch block containing a.
 * @kind problem
 * @id java_metaop_425
 */
import java

from IfStmt branch, Expr a, Expr end
where
  a.getEnclosingCallable() = branch.getEnclosingCallable() and
  end.getEnclosingCallable() = branch.getEnclosingCallable() and
  a = branch.getCondition() and
  end.getEnclosingStmt() instanceof LocalVariableDeclStmt and
  strictlyPostDominates(end.getControlFlowNode(), branch.getControlFlowNode())
select end.getEnclosingStmt(), "This block strictly post-dominates the branch block containing a."
