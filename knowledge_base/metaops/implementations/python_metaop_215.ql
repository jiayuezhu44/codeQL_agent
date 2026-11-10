import python

from Attribute callee, Call previous, Call outer, Attribute previousCallee
where
  // MAIN: the receiver of the outer callable attribute is the preceding call.
  previous = callee.getObject() and
  // C1: this attribute is the callable expression of the selected outer call.
  callee = outer.getFunc() and
  // C2: the preceding call must itself be a method call in the chain.
  previousCallee = previous.getFunc()
select outer, previous
