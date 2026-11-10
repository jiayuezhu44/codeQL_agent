import python
import semmle.python.controlflow.BasicBlocks
from BasicBlock b, BasicBlock succ
where succ = b.getASuccessor()
select b, succ, "Control-flow successor block."
