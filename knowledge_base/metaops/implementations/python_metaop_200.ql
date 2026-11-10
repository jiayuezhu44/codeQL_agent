import python

from Call call, Attribute callee
where
  callee = call.getFunc() and
  callee.getName() = "<TARGET_METHOD_NAME>"
select call, callee, callee.getName()
