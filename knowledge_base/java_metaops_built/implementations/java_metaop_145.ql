/**
 * @name Report literal field initializers
 * @description Reports the literal value directly used to initialize a field.
 * @kind problem
 * @id java_metaop_145
 */
import java

from Field f, IntegerLiteral lit
where
  f.getName() = "target" and
  lit = f.getInitializer()
select lit, "Field is initialized to this literal value."
