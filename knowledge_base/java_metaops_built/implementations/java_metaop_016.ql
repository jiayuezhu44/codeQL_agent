/**
 * @name Class directly implements an interface
 * @description Reports classes that explicitly declare an implemented interface.
 * @kind problem
 * @id java_metaop_016
 */

import java

from Class c, TypeAccess ta
where ta.getType() instanceof Interface and
  ta.getParent*() = c
select c, "This class directly implements an interface."

