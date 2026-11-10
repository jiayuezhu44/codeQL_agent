import python

from Slice s, Expr e
where
  e = s.getStart() and
  e instanceof IntegerLiteral
select s, e, "Slice component expression."
