/**
 * @name Local variable declared as long
 * @description Identifies local variable declarations with primitive long type.
 * @kind problem
 * @id java_metaop_155
 */

import java

from LocalVariableDecl variable
where variable.getType() instanceof PrimitiveType and
  variable.getType().(PrimitiveType).getName() = "long"
select variable, "Local variable is declared as long."
