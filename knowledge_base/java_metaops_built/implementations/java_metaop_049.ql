/**
 * @name Formal parameter has type int
 * @kind problem
 * @problem.severity warning
 * @id java_metaop_049
 */

import java

from Method m, Parameter p
where
  m.getName() = "m" and
  m.getParameter(_) = p and
  p.getType().getName() = "int"
select p, "Formal parameter has type int."
