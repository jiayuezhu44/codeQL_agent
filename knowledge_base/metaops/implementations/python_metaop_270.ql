import python

from Case c, Guard g
where g = c.getGuard()
select c, g, "Guard of this case."
