import python

from Call call, Class c
where c.contains(call) and
  not exists(Class inner |
    inner != c and
    c.contains(inner) and
    inner.contains(call)
  )
select call, c, "Nearest enclosing class of the call."
