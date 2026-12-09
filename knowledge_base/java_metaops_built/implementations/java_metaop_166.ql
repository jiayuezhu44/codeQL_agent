/**
 * @name Local variable initialized to a literal
 * @description Checks whether the local variable target is initialized directly to a literal value.
 * @kind problem
 * @problem.severity warning
 * @id java/metaop-166
 */

import java

from LocalVariableDecl v
where v.getName() = "target" and v.getInitializer() instanceof IntegerLiteral
select v, "Local variable is initialized to a literal value."
