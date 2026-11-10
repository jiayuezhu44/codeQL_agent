import python

from For loop, Call iterable, Function gen, Name callee
where
  iterable = loop.getASubExpression() and
  callee = iterable.getFunc() and
  callee.getId() = gen.getName() and
  gen.isGenerator()
select loop, iterable, "Generator function call is used as a for-loop iterable."
