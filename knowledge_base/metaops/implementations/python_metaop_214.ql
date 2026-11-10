import python

from Call outer, Attribute outerCallee, Call inner, Attribute innerCallee
where
  // MAIN: the outer call invokes an attribute.
  outerCallee = outer.getFunc() and
  // C1: the receiver of that attribute is another call.
  inner = outerCallee.getObject() and
  // C2: the receiver call is itself a method call.
  innerCallee = inner.getFunc()
select outer, inner, "Chained method call: result of inner method call is receiver of outer method call."
