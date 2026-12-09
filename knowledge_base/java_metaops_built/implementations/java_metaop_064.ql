/**
 * @name Formal parameter has Mark annotation
 * @description Reports formal parameters declared with the Mark annotation.
 * @kind problem
 * @id java/metaop064
 * @problem.severity warning
 */

import java

from Parameter p, Annotation a
where
  a = p.getAnAnnotation() and
  a.getType().hasName("Mark")
select p, "Formal parameter is declared with the Mark annotation."
