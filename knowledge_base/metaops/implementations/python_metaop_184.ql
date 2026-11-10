import python

from Call call, Name callee
where callee = call.getFunc() and
  callee.getId() = "hasattr"
select call, "Call invokes hasattr."
