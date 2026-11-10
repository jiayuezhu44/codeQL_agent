import python

from Call call, Class c, Name ctor
where
  ctor = call.getFunc() and
  ctor.getId() = c.getName()
select call, c, "Constructor call creates an instance of this class."
