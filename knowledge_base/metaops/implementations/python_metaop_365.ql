import python

from AsyncFor f, Stmt s
where s = f.getAStmt()
select f, s, "Statement in the async-for body."
