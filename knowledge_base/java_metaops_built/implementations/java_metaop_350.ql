/**
 * @name Get the value of a long literal
 * @description Finds fields named x initialized with the long literal value 42.
 * @kind problem
 * @id java_metaop_350
 */
import java

from Field field, LongLiteral literal
where
  field.getName() = "x" and
  literal = field.getInitializer() and
  literal.toString() = "42L"
select literal, "Long literal value is 42."
