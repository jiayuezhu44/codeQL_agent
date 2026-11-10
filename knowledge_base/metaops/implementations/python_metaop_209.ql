import python

from Call call, Try t
where t.containsInScope(call)
select call, t, "Call is inside this try/except/finally construct in the same scope."
