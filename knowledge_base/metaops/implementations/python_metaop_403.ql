import python

from Stmt s, Try t
where
  t.getASubStatement+() = s
select s, t, "Node/statement is inside exception handling."
