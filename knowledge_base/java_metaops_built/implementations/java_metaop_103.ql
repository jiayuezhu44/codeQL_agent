/**
 * @name Constructor has annotation x
 * @description Checks whether a constructor has annotation x.
 * @kind problem
 * @id java_metaop_103
 */
import java

from Constructor c, Annotation a
where a = c.getAnAnnotation() and a.getType().hasName("Mark")
select c, "Constructor has annotation x."
