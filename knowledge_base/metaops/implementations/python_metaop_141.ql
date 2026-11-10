import python

from Variable v, Name access
where
  // MAIN: select an access of the variable.
  access = v.getAnAccess() and
  // C1: the selected access is a store/write.
  access = v.getAStore() and
  // C2: all accesses of the selected variable are writes.
  not exists(Name load | load = v.getALoad())
select v, access, "Variable access is a write, and the variable has no read accesses."
