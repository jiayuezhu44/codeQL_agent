/**
 * @name Classes with declared annotations
 * @description Finds class declarations that declare one or more annotations.
 * @kind problem
 * @id java_metaop_002
 */

import java

from Class c, Annotation a
where a = c.getAnAnnotation()
select c, "This class declares an annotation."

