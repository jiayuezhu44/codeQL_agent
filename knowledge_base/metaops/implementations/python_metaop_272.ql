import python

from Case c, MatchWildcardPattern p
where p = c.getPattern()
select c, p, "Case is a wildcard case."
