import python

from If i, Stmt s
where s = i.getAStmt() or s = i.getAnOrelse()
select s, i, "Statement is directly in an if branch."
