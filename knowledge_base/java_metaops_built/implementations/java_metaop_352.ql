/**
 * @name Get value of float literal
 * @id java/metaop/352
 * @kind problem
 * @problem.severity warning
 */
import java

from Field f, FloatLiteral literal
where
  f.getName() = "x" and
  literal = f.getInitializer() and
  literal.getFloatValue() = 1.5
select literal, "Float literal value is 1.5."
