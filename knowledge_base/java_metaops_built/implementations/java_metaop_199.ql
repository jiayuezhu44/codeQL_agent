/**
 * @id java_metaop_199
 * @kind problem
 * @problem.severity warning
 */
import java

from FieldAccess access, Field field
where access.getField() = field and field.isPrivate()
select access, "Access to private field."
