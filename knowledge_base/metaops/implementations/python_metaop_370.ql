import python

from Function f, Call call, Attribute callee, Name receiver
where
  // MAIN: the call occurs lexically in this function.
  call.getScope() = f and
  // C1: only asynchronous functions qualify.
  f.isAsync() and
  // C2: the callable is the `sleep` attribute.
  callee = call.getFunc() and
  callee.getName() = "sleep" and
  // C3: the attribute receiver is the name `time`.
  receiver = callee.getObject() and
  receiver.getId() = "time"
select f, call
