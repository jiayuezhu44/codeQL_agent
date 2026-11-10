import python

from Try t, Stmt s
where s = t.getAStmt()
select t, s, "Statement in the try body."
