import python

from Comp c
where exists(For f | f = c.getNthInnerLoop(<TARGET_POSITION>))
select c, "This comprehension is nested."
