import python

from Call call, Name callee
where callee = call.getFunc() and
  callee.getId() = "getattr"
select call, "Call invokes getattr."
