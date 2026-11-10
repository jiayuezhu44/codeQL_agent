import python
from Function f
where f.isAsync() and
  exists(Await a |
    a.getScope() = f
  )
select f
