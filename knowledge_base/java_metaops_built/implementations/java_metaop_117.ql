/**
 * @id java_metaop_117
 * @kind problem
 * @problem.severity warning
 */
import java

from Field f
where f.hasModifier("public")
select f, "Field is explicitly public."
