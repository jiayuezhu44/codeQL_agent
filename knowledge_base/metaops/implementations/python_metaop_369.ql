import python

from Function f, Call call, Attribute callee, Name moduleName
where
  f.contains(call) and
  call.getFunc() = callee and
  callee.getAttr() = "run" and
  callee.getObject() = moduleName and
  moduleName.getId() = "asyncio"
select f, call
