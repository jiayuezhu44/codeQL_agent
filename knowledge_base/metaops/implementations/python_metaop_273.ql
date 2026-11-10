import python

from Stmt s, Case c
where c.containsInScope(s) and s != c
select s, c, "Statement is inside this match case in the same scope."
