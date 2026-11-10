import python
from Subscript s
where not exists(Assign a | a.contains(s)) and not exists(Delete d | d.contains(s))
select s
