import python

from Function f, AssignStmt n
where f.getAStmt() = n
select n, f, "Node occurs directly in this function scope."