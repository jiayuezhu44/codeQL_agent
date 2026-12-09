/**
 * @name Control-flow node dominance
 * @description Reports when one control-flow node dominates another node in the same callable.
 * @kind problem
 * @id java_metaop_427
 */

import java

from LocalVariableDeclStmt a, LocalVariableDeclStmt b
where
  a != b and
  a.getEnclosingCallable() = b.getEnclosingCallable() and
  a.getLocation().getStartColumn() < b.getLocation().getStartColumn() and
  dominates(a.getControlFlowNode(), b.getControlFlowNode())
select b, "This control-flow node is dominated by another node.", a, "Dominating node"
