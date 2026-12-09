/**
 * @id java/short-return-type
 * @kind problem
 * @problem.severity warning
 */

import java

from Method m
where m.getReturnType() instanceof PrimitiveType and
  m.getReturnType().(PrimitiveType).getName() = "short"
select m, "Method returns primitive short."
