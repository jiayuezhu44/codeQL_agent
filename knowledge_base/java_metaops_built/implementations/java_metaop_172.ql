/**
 * @name Access to a local variable
 * @description Identifies accesses to local variables.
 * @kind problem
 * @problem.severity recommendation
 * @id java/local-variable-access
 */

import java

from LocalVariableDeclExpr decl, VarAccess access
where access = decl.getAnAccess()
select access, "Access to local variable."
