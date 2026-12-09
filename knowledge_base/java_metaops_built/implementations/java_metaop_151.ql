/**
 * @name Local variable declared as char
 * @description Finds local variable declarations whose declared type is primitive char.
 * @kind problem
 * @id java/char-local-variable
 * @severity warning
 */

import java

from LocalVariableDecl decl
where
  decl.getType() instanceof PrimitiveType and
  decl.getType().(PrimitiveType).getName() = "char"
select decl, "Local variable is declared as char."

