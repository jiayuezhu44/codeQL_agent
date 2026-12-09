/**
 * @name Overridable method
 * @description Check whether the method is overridable.
 * @kind problem
 * @id java_metaop_108
 */

import java

from Method m
where
  m.isInheritable()
  and not m.isFinal()
  and not m.isStatic()
  and not m.getDeclaringType().isFinal()
select m, "This method can be overridden."
