import python

from Function inner, Function outer
where inner.getEnclosingScope() = outer
select inner, outer, "Function is directly enclosed by this function."
