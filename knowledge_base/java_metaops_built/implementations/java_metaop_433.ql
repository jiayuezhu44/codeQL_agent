/**
 * @name Check dominance-frontier membership
 * @description Reports a control-flow join block in the dominance frontier of a branch block.
 * @kind problem
 * @problem.severity warning
 * @id java/metaop-433
 */

import java

from BasicBlock branch, BasicBlock join, ControlFlowNode node
where
  branch != join and
  branch.inDominanceFrontier(join) and
  node = join.getANode()
select node, "This node is in the dominance frontier of this branch block."
