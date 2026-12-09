/**
 * @name Call-chain reachability
 * @description Check whether method c is reachable from method a.
 * @kind problem
 * @problem.severity warning
 * @id java/metaop-365
 */
import java

from Callable a, Callable b
where
  a.getName() = "a" and
  b.getName() = "c" and
  a.getDeclaringType() = b.getDeclaringType() and
  a.polyCalls+(b)
select b, "Method $@ is reachable from $@.", b, b.getName(), a, a.getName()
