/**
 * @name First formal parameter is named p
 * @description Reports the first formal parameter of method m when its name is p.
 * @kind problem
 * @id java_metaop_048
 */
import java

from Method m, Parameter p
where
  m.getName() = "m" and
  p = m.getParameter(0) and
  p.getName() = "p"
select p, "The first formal parameter is named p."

