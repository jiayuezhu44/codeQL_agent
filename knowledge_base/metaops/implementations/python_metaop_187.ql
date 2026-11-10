import python
from Call call, Name callee
where callee = call.getFunc()
select call, callee.getId(), "Called function name."
