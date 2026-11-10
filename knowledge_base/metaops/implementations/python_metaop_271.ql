import python

from Case c, Stmt s
where s = c.getAStmt()
select c, s, "Statement in the case body."
