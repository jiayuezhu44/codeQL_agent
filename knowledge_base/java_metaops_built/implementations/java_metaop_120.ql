/**
 * @id java/metaop-120
 * @kind problem
 * @problem.severity warning
 */
import java

from Field f
where f.isStatic()
select f, "This field is static."
