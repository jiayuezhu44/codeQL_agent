import python
from Function f, Yield y
where f.isAsync() and y.getScope() = f
select f, y, "Async generator contains yield."
