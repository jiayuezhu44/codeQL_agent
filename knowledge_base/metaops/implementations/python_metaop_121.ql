import python

from Call call
where
  call.getANamedArgumentName() = "timeout"
select call, "Call has a timeout keyword argument"
