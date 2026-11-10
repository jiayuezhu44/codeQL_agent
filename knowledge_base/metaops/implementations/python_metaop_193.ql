import python

from Call call
where call.getPositionalArgumentCount() = 2
select call, call.getPositionalArgumentCount(), "Call positional argument count."
