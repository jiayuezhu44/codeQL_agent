/**
 * @name Resource declared in try-with-resources
 * @description Identify resource declarations that are automatically closed by try-with-resources.
 * @kind problem
 * @id java_metaop_554
 */
import java

from TryStmt t, LocalVariableDeclStmt d
where t.getAResourceDecl() = d
select d, "Resource is automatically closed by try-with-resources."

