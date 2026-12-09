/**
 * @name Define taint source
 * @description Identifies the input parameter of C.m as a taint source.
 * @kind problem
 * @id java/metaop-515
 * @severity warning
 */

import java

from Method m, Parameter p
where
  m.getName() = "m" and
  m.getDeclaringType().getName() = "C" and
  p = m.getAParameter() and
  p.getName() = "input" and
  m.getNumberOfParameters() = 1
select p, "This parameter is a taint source."
