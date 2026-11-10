import python

from Function f, AssignStmt n
where exists(int index | f.getStmt(index) = n)
select n, f