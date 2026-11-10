import python

from Call call, Name callee
where callee = call.getFunc() and
  callee.getId() = "delattr"
select call, "Call invokes delattr."
