import python

from Call call, Name callee, BuiltinVariable b
where callee = call.getFunc() and
  callee.uses(b)
select call, b, "Call resolves to a builtin variable/function name."
