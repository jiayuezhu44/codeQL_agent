import python
from Function f, GlobalVariable v, Name access
where access.getScope() = f and
  access.uses(v)
select f, v, access
