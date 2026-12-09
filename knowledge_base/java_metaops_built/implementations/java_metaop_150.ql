/**
 * @name Boolean local variable declaration
 * @description Identifies local variable declarations with primitive boolean type.
 * @kind problem
 * @id java_metaop_150
 */

import java

from LocalVariableDecl decl
where
  decl.getType() instanceof PrimitiveType and
  decl.getType().(PrimitiveType).getName() = "boolean"
select decl, "Local variable is of primitive boolean type."
