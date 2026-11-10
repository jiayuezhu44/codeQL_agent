import python

from MatchStmt m, Case c
where c = m.getACase()
select m, c, "A case branch of this match statement."
