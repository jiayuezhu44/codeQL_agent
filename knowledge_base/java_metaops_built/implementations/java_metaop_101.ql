/**
 * @name Constructor has a declared annotation
 * @description Checks whether a constructor has a directly declared annotation.
 * @kind problem
 * @id java_metaop_101
 */
import java

from Constructor c, Annotation a
where a = c.getADeclaredAnnotation()
select c, "Constructor has a declared annotation."
