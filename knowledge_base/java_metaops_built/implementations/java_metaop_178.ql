/**
 * @name Read access to a byte variable
 * @description Checks whether the accessed variable is of primitive byte type.
 * @kind problem
 * @problem.severity warning
 * @id java/byte-variable-read
 */

import java

from VarRead access
where
  access.getVariable().getType() instanceof PrimitiveType and
  access.getVariable().getType().(PrimitiveType).hasName("byte")
select access, "Read access to a byte variable."
