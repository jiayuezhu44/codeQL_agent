import python

from Slice s, Expr step
where step = s.getStep()
select s, step, "Slice step expression."
