import python

from Call call, Attribute callee, Name moduleName
where
  callee = call.getFunc() and
  moduleName = callee.getObject() and
  moduleName.getId() = "math"
select call, callee, "Call is syntactically qualified by the specified module."
