import python

from MatchStmt m, Expr subject
where subject = m.getSubject()
select m, subject, "Match subject expression."
