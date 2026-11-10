import python

from Assign a, Attribute attr, Expr value
where
  value = a.getValue() and
  // C1: the assignment has an attribute target.
  attr = a.getATarget()
select attr, value, "Value assigned to this attribute."
