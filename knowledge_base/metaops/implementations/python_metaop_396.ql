import python
from Stmt prev, Stmt cur
where prev.getScope() = cur.getScope() and
  prev.getLocation().getStartLine() < cur.getLocation().getStartLine() and
  not exists(Stmt mid |
    mid.getScope() = cur.getScope() and
    prev.getLocation().getStartLine() < mid.getLocation().getStartLine() and
    mid.getLocation().getStartLine() < cur.getLocation().getStartLine()
  )
select cur, prev
