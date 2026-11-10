import python

from FunctionDef n, Location loc
where loc = n.getLocation() and loc.getStartColumn() = 1
select n, loc.getStartColumn(), "AST node start column."
