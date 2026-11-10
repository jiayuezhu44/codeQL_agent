import python
from With w, Name n
where n.isDefinition() and
  w.contains(n) and
  not exists(Stmt body | body = w.getASubStatement() and body.contains(n))
select w, n, "With-as target candidate."
