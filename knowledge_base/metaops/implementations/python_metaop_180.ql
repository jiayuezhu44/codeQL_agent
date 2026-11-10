import python

from Slice s, IntegerLiteral e
where
  s.getStart() instanceof IntegerLiteral and
  s.getStop() instanceof IntegerLiteral and
  (e = s.getStart() or e = s.getStop())
select s, e, "Slice component expression."
