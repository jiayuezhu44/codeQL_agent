/**
 * @name Get transitive callees of a method
 * @description Reports a method that has a transitive callee.
 * @kind problem
 * @id java_metaop_363
 */

import java

predicate reaches(Callable source, Callable target) {
  source.polyCalls(target)
}

predicate hasIntermediateCall(Callable source, Callable target) {
  exists(Callable middle |
    reaches(source, middle) and
    reaches+(middle, target)
  )
}

from Callable source, Callable target
where hasIntermediateCall(source, target)
select source, "This method has transitive callee " + target.getName() + "."
