import python

from Function f, Parameter p
where
  p = f.getArgByName("<TARGET_PARAMETER_NAME>") and
  exists(p.getPosition())
select p, "Parameter is positional-like."
