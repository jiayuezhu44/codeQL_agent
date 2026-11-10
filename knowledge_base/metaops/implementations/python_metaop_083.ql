import python

from Function f, Return r, Expr e
where r.getScope() = f and
  e = r.getValue()
select f, r, e
