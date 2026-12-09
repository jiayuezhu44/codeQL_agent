/**
 * @name Get the value of a double literal
 * @description Matches a double field named x initialized to 1.5.
 * @kind problem
 * @id java_metaop_351
 */
import java

from Field f, DoubleLiteral lit
where
  f.hasName("x") and
  f.getType().hasName("double") and
  f.getInitializer() = lit and
  lit.toString() = "1.5"
select lit, "Double literal value is 1.5."
