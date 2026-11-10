import python
from Call call, Expr callee
where callee = call.getFunc()
select call, callee, "Called expression."
