import python
from For f, Name target, Name store
where target = f.getASubExpression() and
  target.isDefinition() and
  store.isDefinition() and
  f.contains(store) and
  store.getId() = target.getId() and
  store != target
select f, target, store
