import python
from AssignStmt n, For loop
where
  loop.getBody().contains(n) and
  not loop.getOrelse().contains(n)
select n, loop, "Node is inside the loop body (not the else branch)."