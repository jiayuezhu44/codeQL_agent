import python
from Variable v
where count(Name n | n = v.getAStore() | n) > 1
select v, "Variable is assigned more than once."
