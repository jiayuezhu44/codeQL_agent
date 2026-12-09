/**
 * @name Get a loop variable of for loop
 * @description Identifies variables declared in the initializer of a traditional for loop.
 * @kind problem
 * @id java_metaop_261
 */

import java

from ForStmt loop, LocalVariableDeclExpr declaration, LocalVariableDecl variable
where
  declaration.getParent*() = loop and
  declaration.getVariable() = variable
select variable, "Loop variable declared in this for-loop initializer."
