import python
import semmle.python.Function
import semmle.python.Exprs

from Function f, Call call, Await awaitExpr
where
  f.contains(call) and
  awaitExpr.getValue() = call and
  f.contains(awaitExpr) and
  call.getFunc() instanceof Attribute and
  call.getFunc().(Attribute).getName() = "sleep" and
  call.getFunc().(Attribute).getObject() instanceof Name and
  call.getFunc().(Attribute).getObject().(Name).getId() = "asyncio"
select f, call
