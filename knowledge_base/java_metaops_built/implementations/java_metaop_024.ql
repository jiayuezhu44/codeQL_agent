/**
 * @name Interfaces annotated with Mark
 * @description Reports interface declarations annotated with Mark.
 * @kind problem
 * @problem.severity warning
 * @id java/metaop-024
 */
import java

from Interface i, Annotation a
where
  a = i.getADeclaredAnnotation() and
  a.getType().hasName("Mark")
select i, "This interface is annotated with Mark."
