/**
 * @name Get value of int literal
 * @description Finds fields named x initialized to the integer literal 42.
 * @kind problem
 * @problem.severity warning
 * @id custom/java/metaop-349
 */
import java

from FieldDeclaration field, Field f, IntegerLiteral literal
where
  f = field.getAField() and
  f.getName() = "x" and
  f.getType() instanceof IntegralType and
  f.getType().getName() = "int" and
  literal = f.getInitializer() and
  literal.getIntValue() = 42
select literal, "Field x is initialized to 42."
