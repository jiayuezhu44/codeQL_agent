import python

from Stmt s, Return r, ControlFlowNode sNode, ControlFlowNode rNode
where s.getScope() = r.getScope() and
  sNode.getNode() = s and
  rNode.getNode() = r and
  sNode.strictlyReaches(rNode)
select s, r, "Statement can execute before this return in the same scope."
