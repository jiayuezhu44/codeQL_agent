import python

from GlobalVariable v
where
  exists(Assign a | a.defines(v)) and
  not exists(FunctionDef fd | fd.defines(v))
select v, "Variable is global/module-level."
