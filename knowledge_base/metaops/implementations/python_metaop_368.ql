import python

from Function f, Call call, Attribute attr, Name moduleName
where
  f.isAsync() and
  call.getScope() = f and
  call.getFunc() = attr and
  attr.getName() = "sleep" and
  attr.getObject() = moduleName and
  moduleName.getId() = "time"
select f, call, "Blocking time.sleep call in async function"
