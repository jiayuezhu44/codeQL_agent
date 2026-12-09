/**
 * @name Field initialized to literal
 * @description Checks whether the field is initialized to a literal value.
 * @kind problem
 * @id java/field-initialized-to-literal
 * @problem.severity recommendation
 */
import java

from Field f
where f.getName() = "target" and f.getInitializer() instanceof Literal
select f, "Field is initialized to a literal value."
