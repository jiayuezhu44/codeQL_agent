import python

from AssignStmt n, File f
where f = n.getLocation().getFile()
select n, f.getAbsolutePath(), "Source file containing this AST node."