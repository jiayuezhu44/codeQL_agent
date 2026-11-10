import python

from Call c
where c.getPositionalArgumentCount() = 2
select c, c.getPositionalArgumentCount(), "Call has this many positional arguments."
