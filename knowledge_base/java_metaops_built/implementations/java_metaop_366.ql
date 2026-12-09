/**
 * @name Get one call path between methods
 * @description Gets a call path between methods.
 * @kind problem
 * @problem.severity recommendation
 * @id java/metaop-366
 */
import java

from Callable a, Callable b, Callable c, Call ab, Call bc
where
  ab.getCaller() = a and ab.getCallee() = b and
  bc.getCaller() = b and bc.getCallee() = c
select a, "Call path: " + a.getName() + " -> " + b.getName() + " -> " + c.getName()
