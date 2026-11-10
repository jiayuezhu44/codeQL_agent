import python

from GlobalVariable v, Name store, For loop, Assign assignment
where
  store = v.getAStore() and
  loop.contains(store) and
  assignment.defines(v) and
  loop.contains(assignment)
select v, store, loop
