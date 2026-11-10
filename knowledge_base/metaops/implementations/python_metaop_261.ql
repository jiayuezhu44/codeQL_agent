import python
from Stmt loop, Continue c
where (loop instanceof For or loop instanceof While) and
  loop.contains(c) and
  c.getScope() = loop.getScope()
select loop, c
