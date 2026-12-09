/**
 * @name Record has annotation x
 * @description Checks whether a record declaration has the specified annotation.
 * @kind problem
 * @problem.severity warning
 * @id java_metaop_312
 * @type relationship
 */
import java

from Record r, Annotation a
where
  a = r.getADeclaredAnnotation() and
  a.getType().hasName("Mark")
select r, "Record has annotation x"
