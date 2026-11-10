import python

from AssignStmt n, Location loc
where loc = n.getLocation() and loc.getEndLine() = 4
select n, loc.getEndLine(), "AST node end line."
