import python
import semmle.python.Comprehensions

from Comp comp, Expr output
where
  output = comp.getElt() and
  exists(If filter | filter = comp.getNthInnerLoop(0).getAStmt())
select comp, "Use the dedicated comprehension/generator AST class and its component predicates to extract exactly the requested output/target/iter/filter part."