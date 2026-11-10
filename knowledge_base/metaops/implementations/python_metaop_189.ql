import python
from Call call, Attribute callee
where callee = call.getFunc()
select call, callee.getObject(), "Method receiver."
