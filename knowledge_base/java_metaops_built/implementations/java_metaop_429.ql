/**
 * @name Control-flow node post-dominance
 * @description A local variable declaration is strictly post-dominated by another declaration.
 * @id java-metaop-429
 * @kind problem
 * @problem.severity recommendation
 */
import java

from LocalVariableDeclStmt a, LocalVariableDeclStmt b
where
  a.getEnclosingCallable() = b.getEnclosingCallable() and
  a != b and
  strictlyPostDominates(b.getControlFlowNode(), a.getControlFlowNode())
select b, "This declaration post-dominates " + a.toString()
