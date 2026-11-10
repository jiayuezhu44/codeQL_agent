import python

from Function f
where exists(f.getReturnNode()) and exists(f.getFallthroughNode())
select f, "Function may implicitly return None."
