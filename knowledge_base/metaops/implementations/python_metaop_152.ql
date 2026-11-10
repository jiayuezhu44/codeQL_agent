import python

from GlobalVariable v, Name store, Try t, ExceptionHandler h
where
  store = v.getAStore() and
  h = t.getAHandler() and
  h.contains(store)
select v, store, t
