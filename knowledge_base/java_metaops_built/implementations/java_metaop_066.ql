/**
 * @name Method parameter annotated with Mark
 * @description Finds formal parameters with a declaration annotation of type Mark.
 * @kind problem
 * @id java/java_metaop_066
 * @problem.severity warning
 */
import java

from Parameter p, Annotation a
where
  a = p.getAnAnnotation() and
  a.getType().getName() = "Mark"
select p, "This parameter has a Mark annotation."
