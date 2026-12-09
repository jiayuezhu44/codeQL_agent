/**
 * @name Local variable has array type
 * @description Identifies local variable declarations whose declared type is an array.
 * @kind problem
 * @problem.severity warning
 * @id java/local-variable-array-type
 */

import java

from LocalVariableDeclExpr decl
where decl.getTypeAccess() instanceof ArrayTypeAccess
select decl, "Local variable is declared with an array type."
