/**
 * @name Access to a long variable
 * @description Checks whether the accessed variable has primitive long type.
 * @kind problem
 * @id java_metaop_181
 */

import java

from VarRead access
where access.getVariable().getType() instanceof PrimitiveType and
  access.getVariable().getType().(PrimitiveType).hasName("long")
select access, "Access to a long variable."

