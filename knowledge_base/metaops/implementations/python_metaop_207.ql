import python

from Call call, For loop
where
  loop.containsInScope(call) and
  call.toString() = "range()"
select call, loop, "Call is inside this loop in the same scope."
