/**
 * @name Access to boxed variable
 * @description Reports accesses to variables declared with a boxed primitive type.
 * @kind problem
 * @id java_metaop_184
 */

import java

from VarAccess access, Variable variable, BoxedType boxed
where
  access.getVariable() = variable and
  variable.getType() = boxed
select access, "Access to a boxed variable."

