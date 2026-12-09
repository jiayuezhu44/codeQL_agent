/**
 * @name Method annotated with x
 * @description Finds methods with the Mark annotation.
 * @kind problem
 * @id java_metaop_089
 */

import java

from Method m, Annotation a
where a = m.getAnAnnotation() and a.getType().getName() = "Mark"
select m, "This method has the Mark annotation."
