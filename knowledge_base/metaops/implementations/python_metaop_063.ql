import python

from Function f
where
  not f.isMethod() and
  not f.isGenerator()
select f, "Function is a non-method, non-generator function."
