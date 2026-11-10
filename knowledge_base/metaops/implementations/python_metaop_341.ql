import python

from Try t
where exists(t.getAFinalstmt())
select t, "Try statement has a finally branch."
