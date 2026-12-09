/**
 * @name Fields with declared annotations
 * @description Finds fields with at least one annotation declared directly on the field.
 * @kind problem
 * @id java_metaop_139
 * @problem.severity warning
 */

import java

from Field f
where f.hasDeclaredAnnotation()
select f, "Field has a declared annotation."

