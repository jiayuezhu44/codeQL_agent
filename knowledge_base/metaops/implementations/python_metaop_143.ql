import python
from Variable v, Name n, Assign a, Expr value
where n.defines(v) and a.contains(n) and value = a.getValue()
select v, value, "Expression assigned to this variable."
