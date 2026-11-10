import python
from Variable v, Name store, If branch
where store = v.getAStore() and branch.contains(store)
select v, store, branch
