import python
import semmle.python.controlflow.BasicBlocks
from BasicBlock b, BasicBlock pred
where pred = b.getAPredecessor()
select b, pred, "Control-flow predecessor block."
