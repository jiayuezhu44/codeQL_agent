/**
 * @name Access to a float variable
 * @description Reports reads of variables declared with primitive float type.
 * @kind problem
 * @id java/float-variable-access
 * @severity recommendation
 */

import java

from VarAccess access, Variable variable
where
  access.getVariable() = variable and
  variable.getType() instanceof PrimitiveType and
  variable.getType().(PrimitiveType).hasName("float")
select access, "Access to float variable."
