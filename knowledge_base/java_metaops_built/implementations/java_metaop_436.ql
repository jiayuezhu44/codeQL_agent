/**
 * @name Nodes in the same basic block
 * @description Reports pairs of distinct local variable declaration statements in the same callable and basic block.
 * @kind problem
 * @id java/nodes-same-basic-block
 * @problem.severity recommendation
 */
import java

from LocalVariableDeclStmt a, LocalVariableDeclStmt b, Callable c
where
  a != b and
  a.getBasicBlock() = b.getBasicBlock() and
  a.getEnclosingCallable() = c and
  b.getEnclosingCallable() = c and
  a.getLocation().getStartLine() <= b.getLocation().getStartLine()
select a, "This node is in the same basic block as the other node.", b,
  "This node is in the same basic block as the other node."
