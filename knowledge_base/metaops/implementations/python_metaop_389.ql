import python

from AssignStmt n, Module m
where n.getEnclosingModule() = m
select n, m, "Module containing this AST node."