import python

from AssignStmt n, Module m, Scope s
where
  m = n.getEnclosingModule() and
  s = n.getScope() and
  s instanceof Module
select n, m, "Node is a direct module-level statement."