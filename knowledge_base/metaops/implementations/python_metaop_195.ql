import python

from Call c, Keyword k
where c.getAKeyword() = k and k.getArg() = "timeout"
select c, "Call passes timeout as a keyword argument"
