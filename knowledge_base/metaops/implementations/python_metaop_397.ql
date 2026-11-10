import python
from Stmt cur, Stmt next
where cur.getScope() = next.getScope() and
  cur.getLocation().getStartLine() < next.getLocation().getStartLine() and
  not exists(Stmt mid |
    mid.getScope() = cur.getScope() and
    cur.getLocation().getStartLine() < mid.getLocation().getStartLine() and
    mid.getLocation().getStartLine() < next.getLocation().getStartLine()
  )
select cur, next
