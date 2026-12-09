/**
 * @name Get signature of target(int)
 * @description Finds declarations named target with exactly one int parameter.
 * @kind problem
 * @id java/target-int-signature
 * @problem.severity warning
 */

import java

from Method m, Parameter p, PrimitiveType pt
where
  m.getName() = "target" and
  p = m.getAParameter() and
  not exists(Parameter other | other = m.getAParameter() and other != p) and
  pt = p.getType() and
  pt.hasName("int")
select m, "Method target has signature target(int)."
