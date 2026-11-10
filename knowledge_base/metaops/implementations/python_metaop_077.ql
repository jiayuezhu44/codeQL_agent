import python

from Function f
where f.getPositionalParameterCount() = 2
select f, f.getPositionalParameterCount(), "Function has this many declared non-star parameters."
