import python
from AsyncWith w, Name n
where w.contains(n) and n.isDefinition()
select w, n, "Async-with as-target candidate."
