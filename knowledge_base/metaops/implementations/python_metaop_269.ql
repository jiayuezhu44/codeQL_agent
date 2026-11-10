import python

from Case c, MatchLiteralPattern p
where c.getASubPattern() = p
select c, p, "Case pattern."
