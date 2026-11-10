import python
from Stmt loop, Break b
where (loop instanceof For or loop instanceof While) and
  loop.contains(b) and
  b.getScope() = loop.getScope()
select loop, b
