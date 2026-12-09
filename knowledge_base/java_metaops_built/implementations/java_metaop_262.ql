/**
 * @name Enhanced for loop variable
 * @description Gets the loop variable of a for-each loop.
 * @kind problem
 * @id java_metaop_262
 * @problem.severity warning
 */

import java

from EnhancedForStmt loop, LocalVariableDecl variable
where variable = loop.getVariable().getVariable()
select variable, "Enhanced for loop variable"
