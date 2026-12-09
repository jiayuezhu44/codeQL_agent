/**
 * @name Transitive callers of a method
 * @description Reports methods that call another method through at least one intermediate callable.
 * @kind problem
 * @id java_metaop_364
 */

import java

from Callable target, Callable caller, Callable intermediate
where caller != target and
  intermediate != caller and
  intermediate != target and
  caller.polyCalls(intermediate) and
  intermediate.polyCalls+(target)
select caller, "This method calls $@ transitively.", target, target.getName()
