import python

from Call call, Name callee
where callee = call.getFunc() and
  callee.getId() = "setattr"
select call, "Call invokes setattr."
