/**
 * @name Local variable initialized from another local variable
 * @description Checks whether a local variable is initialized directly from a local variable read.
 * @kind problem
 * @id custom/java/local-variable-initialized-from-local
 * @problem.severity warning
 */

import java

from LocalVariableDeclExpr decl, VarRead read
where decl.getInit() = read
select decl, "Local variable is initialized from another local variable."

