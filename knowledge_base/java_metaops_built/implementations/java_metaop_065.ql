/**
 * @name Get declared Mark annotation on formal parameters
 * @description Reports formal parameters with a declared Mark annotation.
 * @kind problem
 * @id java/declared-mark-parameter
 * @problem.severity warning
 */

import java

from Parameter p, DeclAnnotation ann
where
  p.getADeclaredAnnotation() = ann and
  ann.getType().hasName("Mark")
select p, "Formal parameter has a declared Mark annotation."
